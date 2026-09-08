"""Transforma o conteudo do Word em um SOW estruturado.

A leitura e por rotulo, aceitando portugues e ingles, porque documentos de SOW
circulam nas duas linguas dentro da mesma empresa. Rotulos que nao caem em nenhum
campo do nucleo nao sao descartados: viram extras, e o mapa de campos decide se
alguma coisa na tela os recebe.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from snow_sow.errors import ExtractionError
from snow_sow.ingest.docx_reader import DocxContent, normalize_label
from snow_sow.models import Deliverable, SourceDocument, StatementOfWork

# Nome canonico do campo e os rotulos que o documento pode usar para ele.
LABELS: dict[str, tuple[str, ...]] = {
    "title": ("titulo", "title", "objeto", "assunto", "nome do sow"),
    "requester_email": ("solicitante", "requester", "requisitante", "email do solicitante"),
    "vendor_name": ("fornecedor", "vendor", "supplier", "prestador", "contratada"),
    "project_name": ("projeto", "project", "nome do projeto"),
    "start_date": ("inicio", "data de inicio", "start date", "vigencia inicio"),
    "end_date": ("fim", "termino", "data de termino", "end date", "vigencia fim"),
    "total_value": ("valor total", "valor", "total value", "amount", "total"),
    "currency": ("moeda", "currency"),
    "cost_center": ("centro de custo", "cost center"),
    "contract_reference": ("contrato", "contract", "referencia", "numero do contrato"),
}

SCOPE_HEADINGS = ("escopo", "scope", "objeto do servico", "descricao dos servicos")
DELIVERABLE_HEADERS = ("entrega", "entregavel", "deliverable", "descricao", "description")
DATE_HEADERS = ("data", "prazo", "due", "vencimento")
AMOUNT_HEADERS = ("valor", "amount", "preco")

DATE_FORMATS = ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y")


def extract_sow(
    content: DocxContent,
    *,
    default_requester: str | None = None,
    default_cost_center: str | None = None,
) -> StatementOfWork:
    """Le o documento e devolve o SOW correspondente."""
    pairs = content.pairs
    notes: list[str] = []

    core, used_labels = _collect_core(pairs, notes)

    title = core.get("title") or _fallback_title(content)
    if not title:
        raise ExtractionError(
            "titulo nao encontrado. Inclua uma linha como 'Titulo: ...' no documento"
        )

    scope = _extract_scope(content)
    deliverables = _extract_deliverables(content, notes)
    extras = {
        _to_canonical(label): value for label, value in pairs.items() if label not in used_labels
    }

    sow = StatementOfWork(
        title=title,
        requester_email=core.get("requester_email") or default_requester,
        vendor_name=core.get("vendor_name"),
        project_name=core.get("project_name"),
        start_date=_parse_date(core.get("start_date"), "start_date", notes),
        end_date=_parse_date(core.get("end_date"), "end_date", notes),
        total_value=_parse_money(core.get("total_value"), notes),
        currency=core.get("currency") or "BRL",
        cost_center=core.get("cost_center") or default_cost_center,
        contract_reference=core.get("contract_reference"),
        scope=scope,
        deliverables=deliverables,
        extras=extras,
        notes=notes,
    )
    sow.source = SourceDocument(
        path=str(content.path),
        sha256=content.sha256,
        paragraph_count=len(content.paragraphs),
        table_count=len(content.tables),
    )
    return sow


def _collect_core(pairs: dict[str, str], notes: list[str]) -> tuple[dict[str, str], set[str]]:
    """Casa os rotulos do documento com os campos do nucleo."""
    core: dict[str, str] = {}
    used: set[str] = set()

    for canonical, aliases in LABELS.items():
        for label, value in pairs.items():
            if canonical in core:
                break
            # Rotulo exato vence; prefixo cobre "Fornecedor (razao social)".
            if label in aliases or any(label.startswith(alias) for alias in aliases):
                core[canonical] = value
                used.add(label)

    faltando = [name for name in ("vendor_name", "start_date", "end_date") if name not in core]
    if faltando:
        notes.append("nao encontrado no documento: " + ", ".join(faltando))

    return core, used


def _fallback_title(content: DocxContent) -> str | None:
    """Sem rotulo de titulo, usa o primeiro paragrafo que pareca um titulo."""
    for paragraph in content.paragraphs[:5]:
        if paragraph.looks_like_heading and len(paragraph.text) > 3:
            return paragraph.text
    return None


def _extract_scope(content: DocxContent) -> str | None:
    """Junta os paragrafos que vem logo depois do titulo de escopo."""
    blocks = content.paragraphs
    for index, paragraph in enumerate(blocks):
        if normalize_label(paragraph.text) not in SCOPE_HEADINGS:
            continue

        coletados: list[str] = []
        for seguinte in blocks[index + 1 :]:
            if seguinte.looks_like_heading and coletados:
                break
            coletados.append(seguinte.text)
        if coletados:
            return "\n".join(coletados).strip()
    return None


def _extract_deliverables(content: DocxContent, notes: list[str]) -> list[Deliverable]:
    """Le a tabela de entregas, quando o documento traz uma."""
    for table in content.tables:
        header = [normalize_label(cell) for cell in table.header]
        posicao = _column_index(header, DELIVERABLE_HEADERS)
        if posicao is None:
            continue

        coluna_data = _column_index(header, DATE_HEADERS)
        coluna_valor = _column_index(header, AMOUNT_HEADERS)
        entregas: list[Deliverable] = []

        for row in table.body:
            descricao = row[posicao].strip() if posicao < len(row) else ""
            if not descricao:
                continue
            entregas.append(
                Deliverable(
                    description=descricao,
                    due_date=_parse_date(_cell(row, coluna_data), "due_date", notes),
                    amount=_parse_money(_cell(row, coluna_valor), notes),
                )
            )

        if entregas:
            return entregas

    return []


def _column_index(header: list[str], candidates: tuple[str, ...]) -> int | None:
    """Posicao da primeira coluna cujo cabecalho casa com algum candidato."""
    for index, name in enumerate(header):
        if any(candidate in name for candidate in candidates):
            return index
    return None


def _cell(row: tuple[str, ...], index: int | None) -> str | None:
    """Valor da celula, tolerando linha mais curta que o cabecalho."""
    if index is None or index >= len(row):
        return None
    return row[index].strip() or None


def _parse_date(value: str | None, field: str, notes: list[str]) -> date | None:
    """Aceita os formatos de data que aparecem em documento brasileiro."""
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


def _parse_money(value: str | None, notes: list[str]) -> Decimal | None:
    """Converte valores no formato brasileiro ou americano."""
    if not value:
        return None
    limpo = re.sub(r"[^\d,.\-]", "", value)
    if not limpo:
        return None
    if "," in limpo and "." in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    elif "," in limpo:
        limpo = limpo.replace(",", ".")
    try:
        return Decimal(limpo)
    except InvalidOperation:
        notes.append(f"valor nao reconhecido: '{value}'")
        return None


def _to_canonical(label: str) -> str:
    """Converte um rotulo livre em nome canonico utilizavel no mapa de campos."""
    return re.sub(r"[^a-z0-9]+", "_", label).strip("_")
