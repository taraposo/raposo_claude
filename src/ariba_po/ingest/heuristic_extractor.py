"""Extracao sem chamada de API, para formularios padronizados.

Serve para dois casos: rodar em massa sem custo quando o documento segue o modelo
interno, e servir de rede de seguranca quando a chave da Anthropic nao esta disponivel.
Linhas de tabela extraidas do Word chegam aqui no formato "coluna | coluna | coluna".
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from ariba_po.config import Settings, get_settings
from ariba_po.errors import ExtractionError
from ariba_po.ingest.base import LoadedDocument
from ariba_po.ingest.schema import DraftLineItem, DraftRequisition, DraftSupplier
from ariba_po.models import Requisition, SourceDocument

LABELS: dict[str, tuple[str, ...]] = {
    "title": ("titulo", "assunto", "objeto"),
    "requester_email": ("solicitante", "requisitante", "email do solicitante"),
    "supplier_name": ("fornecedor", "razao social"),
    "supplier_id": ("id do fornecedor", "codigo do fornecedor", "supplier id"),
    "tax_id": ("cnpj", "cpf"),
    "contact_email": ("email do fornecedor", "contato"),
    "cost_center": ("centro de custo", "cost center"),
    "company_code": ("empresa", "codigo da empresa", "company code"),
    "gl_account": ("conta contabil", "conta razao", "gl account"),
    "internal_order": ("ordem interna",),
    "wbs_element": ("elemento pep", "wbs"),
    "justification": ("justificativa", "motivo"),
    "external_reference": ("referencia", "proposta", "contrato", "numero do documento"),
    "currency": ("moeda",),
}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


class HeuristicExtractor:
    """Extrator por rotulos e tabelas."""

    name = "heuristic"

    def __init__(self, settings: Settings | None = None) -> None:
        """Guarda a configuracao usada para preencher valores padrao."""
        self.settings = settings or get_settings()

    def extract(self, document: LoadedDocument) -> Requisition:
        """Le rotulos e linhas de tabela e monta a requisicao."""
        if not document.text:
            raise ExtractionError(
                f"o documento {document.path.name} nao tem texto legivel para o extrator heuristico"
            )

        lines = [line.strip() for line in document.text.splitlines() if line.strip()]
        fields = self._collect_fields(lines)
        currency = (fields.get("currency") or "BRL").upper()[:3]
        items = self._collect_items(lines, currency)

        if not items:
            raise ExtractionError(
                "nenhum item de linha reconhecido. "
                "Use o extrator claude para documentos fora do formulario padrao."
            )

        supplier_name = fields.get("supplier_name")
        if not supplier_name:
            raise ExtractionError("fornecedor nao encontrado no documento")

        draft = DraftRequisition(
            title=fields.get("title") or f"Requisicao a partir de {document.path.name}",
            requester_email=fields.get("requester_email") or self._find_email(lines),
            supplier=DraftSupplier(
                name=supplier_name,
                ariba_supplier_id=fields.get("supplier_id"),
                tax_id=fields.get("tax_id"),
                contact_email=fields.get("contact_email"),
            ),
            line_items=items,
            cost_center=fields.get("cost_center"),
            company_code=fields.get("company_code"),
            gl_account=fields.get("gl_account"),
            internal_order=fields.get("internal_order"),
            wbs_element=fields.get("wbs_element"),
            justification=fields.get("justification"),
            external_reference=fields.get("external_reference"),
            confidence=0.6,
            notes=["extraido por regras de rotulo, sem leitura semantica do documento"],
        )

        requisition = draft.to_domain(
            default_requester=self.settings.default_requester_email,
            default_cost_center=self.settings.default_cost_center,
            default_company_code=self.settings.default_company_code,
        )
        requisition.source = SourceDocument(
            path=str(document.path),
            media_type=document.media_type,
            sha256=document.sha256,
            page_count=document.page_count,
        )
        return requisition

    def _collect_fields(self, lines: list[str]) -> dict[str, str]:
        """Encontra os pares rotulo e valor presentes no texto."""
        found: dict[str, str] = {}
        for line in lines:
            if ":" not in line:
                continue
            raw_label, _, raw_value = line.partition(":")
            label = _normalize(raw_label)
            value = raw_value.strip().strip("|").strip()
            if not value:
                continue
            for field, aliases in LABELS.items():
                if field in found:
                    continue
                if any(label == alias or label.startswith(alias) for alias in aliases):
                    found[field] = value
                    break
        return found

    def _collect_items(self, lines: list[str], currency: str) -> list[DraftLineItem]:
        """Interpreta linhas de tabela no formato descricao, quantidade, unidade e preco."""
        items: list[DraftLineItem] = []
        for line in lines:
            if "|" not in line:
                continue
            parts = [part.strip() for part in line.split("|")]
            parts = [part for part in parts if part]
            if len(parts) < 4:
                continue

            # "Item 3: Notebook" vira "Notebook", mas uma celula que so tem o rotulo
            # continua sendo a descricao, para nao descartar a linha em silencio.
            description = re.sub(r"(?i)^item\s*\d*\s*[:.-]?\s*", "", parts[0]).strip() or parts[0]
            quantity = _to_decimal(parts[1])
            unit_price = _to_decimal(parts[3])
            if description == "" or quantity is None or unit_price is None or quantity <= 0:
                continue

            items.append(
                DraftLineItem(
                    description=description,
                    quantity=float(quantity),
                    unit_of_measure=parts[2].upper()[:3] or "EA",
                    unit_price=float(unit_price),
                    currency=(parts[4].upper()[:3] if len(parts) > 4 else currency),
                )
            )
        return items

    def _find_email(self, lines: list[str]) -> str | None:
        """Usa o primeiro email do documento como solicitante quando o rotulo falta."""
        for line in lines:
            match = EMAIL_RE.search(line)
            if match:
                return match.group(0)
        return None


def _normalize(text: str) -> str:
    """Remove acentos e espacos extras para comparar rotulos."""
    stripped = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(c for c in stripped if not unicodedata.combining(c)).strip()


def _to_decimal(value: str) -> Decimal | None:
    """Converte numeros no formato brasileiro ou americano."""
    cleaned = re.sub(r"[^\d,.\-]", "", value)
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None
