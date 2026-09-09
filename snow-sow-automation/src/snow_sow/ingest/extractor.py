"""Transforma o conteudo do Word em um SOW estruturado.

Os nomes canonicos seguem os rotulos do formulario u_sow_contracts. Os rotulos
aceitos no documento vem em portugues e em ingles, porque SOW circula nas duas
linguas dentro da mesma empresa.

Rotulo que nao cai em nenhum campo do nucleo nao e descartado: vira extra com o
nome normalizado, e se o mapa de campos tiver um canonico com esse mesmo nome, o
valor chega na tela sem ninguem escrever codigo.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from snow_sow.errors import ExtractionError
from snow_sow.ingest.docx_reader import DocxContent, normalize_label
from snow_sow.models import SourceDocument, StatementOfWork

# Nome canonico do campo na tela e os rotulos que o documento pode usar.
LABELS: dict[str, tuple[str, ...]] = {
    "sow_name": ("sow name", "nome do sow", "titulo", "title", "objeto"),
    "vendor": ("vendor", "fornecedor", "supplier", "prestador", "contratada"),
    "sow_type": ("sow type", "tipo de sow", "tipo"),
    "function": ("function", "funcao", "area"),
    "sow_owner": ("sow owner", "responsavel", "dono do sow", "owner"),
    "sow_total_value": ("sow total value", "valor total", "total value", "valor"),
    "sow_opex_value": ("sow opex value", "valor opex", "opex"),
    "sow_capex_value": ("sow capex value", "valor capex", "capex"),
    "sow_transformation_value": (
        "sow transformation value",
        "valor transformacao",
        "transformation",
    ),
    "currency": ("currency", "moeda"),
    "budget": ("budget", "orcamento"),
    "commercial_approver": ("commercial approver", "aprovador comercial"),
    "contracting_approach": ("contracting approach", "modelo de contratacao"),
    "start_date": ("start date", "data de inicio", "inicio", "vigencia inicio"),
    "end_date": ("end date", "data de termino", "termino", "fim", "vigencia fim"),
    "comments_for_approver": ("comments for approver", "comentarios para o aprovador"),
    "ppm_project_id": ("ppm project id", "projeto ppm", "id do projeto"),
    "portfolio": ("portfolio", "portfolio"),
    "vendor_sow_number": ("vendor sow number", "numero do sow do fornecedor"),
    "po_number": ("po number", "numero do po", "numero da po"),
    "po_expiry_date": ("po expiry date", "validade do po", "vencimento do po"),
    "parent_contract": ("parent contract", "contrato pai", "contrato"),
    "business_capability": ("business capability", "capacidade de negocio"),
}

DATE_FIELDS = ("start_date", "end_date", "po_expiry_date")
MONEY_FIELDS = (
    "sow_total_value",
    "sow_opex_value",
    "sow_capex_value",
    "sow_transformation_value",
)

# O campo Description e obrigatorio na tela e raramente tem rotulo proprio no
# documento: ele e a secao inteira que segue um destes titulos.
DESCRIPTION_HEADINGS = (
    "descricao",
    "description",
    "escopo",
    "scope",
    "objeto do servico",
    "sow description",
)

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d.%m.%Y", "%m/%d/%Y")


def extract_sow(
    content: DocxContent,
    *,
    default_owner: str | None = None,
    default_currency: str | None = None,
) -> StatementOfWork:
    """Le o documento e devolve o SOW correspondente."""
    pairs = content.pairs
    notes: list[str] = []

    bruto, rotulos_usados = _collect_core(pairs)

    nome = bruto.get("sow_name") or _fallback_name(content)
    if not nome:
        raise ExtractionError(
            "SOW Name nao encontrado. Inclua uma linha como 'SOW Name: ...' no documento"
        )

    campos: dict[str, object] = {
        chave: valor
        for chave, valor in bruto.items()
        if chave not in DATE_FIELDS and chave not in MONEY_FIELDS
    }
    for chave in DATE_FIELDS:
        campos[chave] = _parse_date(bruto.get(chave), chave, notes)
    for chave in MONEY_FIELDS:
        campos[chave] = _parse_money(bruto.get(chave), chave, notes)

    campos["sow_name"] = nome
    campos["description"] = _extract_description(content)
    campos.setdefault("sow_owner", None)
    if not campos.get("sow_owner"):
        campos["sow_owner"] = default_owner
    if not campos.get("currency"):
        campos["currency"] = default_currency or "USD"

    extras = {
        _to_canonical(rotulo): valor
        for rotulo, valor in pairs.items()
        if rotulo not in rotulos_usados
    }

    faltando = [nome for nome in ("vendor", "start_date", "end_date") if not campos.get(nome)]
    if faltando:
        notes.append("nao encontrado no documento: " + ", ".join(faltando))

    sow = StatementOfWork(**campos, extras=extras, notes=notes)  # type: ignore[arg-type]
    sow.source = SourceDocument(
        path=str(content.path),
        sha256=content.sha256,
        paragraph_count=len(content.paragraphs),
        table_count=len(content.tables),
    )
    return sow


def _collect_core(pairs: dict[str, str]) -> tuple[dict[str, str], set[str]]:
    """Casa os rotulos do documento com os campos do nucleo."""
    core: dict[str, str] = {}
    usados: set[str] = set()

    for canonico, apelidos in LABELS.items():
        for rotulo, valor in pairs.items():
            if canonico in core:
                break
            # Rotulo exato vence; prefixo cobre "Vendor (razao social)".
            if rotulo in apelidos or any(rotulo.startswith(apelido) for apelido in apelidos):
                core[canonico] = valor
                usados.add(rotulo)

    return core, usados


def _fallback_name(content: DocxContent) -> str | None:
    """Sem rotulo, usa o primeiro paragrafo que pareca um titulo."""
    for paragrafo in content.paragraphs[:5]:
        if paragrafo.looks_like_heading and len(paragrafo.text) > 3:
            return paragrafo.text
    return None


def _extract_description(content: DocxContent) -> str | None:
    """Junta os paragrafos que vem logo depois do titulo de descricao."""
    blocos = content.paragraphs
    for indice, paragrafo in enumerate(blocos):
        if normalize_label(paragrafo.text) not in DESCRIPTION_HEADINGS:
            continue

        coletados: list[str] = []
        for seguinte in blocos[indice + 1 :]:
            if seguinte.looks_like_heading and coletados:
                break
            coletados.append(seguinte.text)
        if coletados:
            return "\n".join(coletados).strip()
    return None


def _parse_date(value: str | None, field: str, notes: list[str]) -> date | None:
    """Aceita os formatos de data que aparecem em documento corporativo."""
    if not value:
        return None
    texto = value.strip()
    for formato in DATE_FORMATS:
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    notes.append(f"data nao reconhecida em {field}: '{texto}'")
    return None


def _parse_money(value: str | None, field: str, notes: list[str]) -> Decimal | None:
    """Converte valores no formato brasileiro ou americano."""
    if not value:
        return None
    limpo = re.sub(r"[^\d,.\-]", "", value)
    if not limpo:
        return None
    if "," in limpo and "." in limpo:
        # O separador que aparece por ultimo e o decimal.
        if limpo.rfind(",") > limpo.rfind("."):
            limpo = limpo.replace(".", "").replace(",", ".")
        else:
            limpo = limpo.replace(",", "")
    elif "," in limpo:
        limpo = limpo.replace(",", ".")
    try:
        return Decimal(limpo)
    except InvalidOperation:
        notes.append(f"valor nao reconhecido em {field}: '{value}'")
        return None


def _to_canonical(label: str) -> str:
    """Converte um rotulo livre em nome canonico utilizavel no mapa de campos."""
    return re.sub(r"[^a-z0-9]+", "_", label).strip("_")
