"""Leitura estrutural de um documento Word.

Le paragrafos e tabelas na ordem em que aparecem no arquivo. A ordem importa:
o escopo de um SOW quase sempre e o texto que vem logo depois de um titulo, e
sem a ordem original nao da para saber o que vem depois do que.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from snow_sow.errors import DocumentError

# Rotulos costumam vir como "Fornecedor:" ou "Fornecedor -" antes do valor.
PAIR_SEPARATORS = (":", " - ", " \u2013 ")


@dataclass(frozen=True, slots=True)
class TextBlock:
    """Um paragrafo do documento."""

    text: str
    style: str = ""

    @property
    def looks_like_heading(self) -> bool:
        """Titulo de secao, por estilo do Word ou pela forma da linha."""
        if self.style.lower().startswith(("heading", "titulo", "título")):
            return True
        stripped = self.text.strip()
        if not stripped or len(stripped) > 60:
            return False
        return stripped == stripped.upper() or not stripped.endswith((".", ";", ","))


@dataclass(frozen=True, slots=True)
class TableBlock:
    """Uma tabela do documento, ja reduzida a texto."""

    rows: tuple[tuple[str, ...], ...]

    @property
    def header(self) -> tuple[str, ...]:
        """Primeira linha, tratada como cabecalho."""
        return self.rows[0] if self.rows else ()

    @property
    def body(self) -> tuple[tuple[str, ...], ...]:
        """Linhas de dados, sem o cabecalho."""
        return self.rows[1:] if len(self.rows) > 1 else ()


@dataclass(slots=True)
class DocxContent:
    """Conteudo lido de um arquivo Word."""

    path: Path
    sha256: str
    blocks: list[TextBlock | TableBlock] = field(default_factory=list)

    @property
    def paragraphs(self) -> list[TextBlock]:
        """Somente os paragrafos, na ordem do documento."""
        return [b for b in self.blocks if isinstance(b, TextBlock)]

    @property
    def tables(self) -> list[TableBlock]:
        """Somente as tabelas, na ordem do documento."""
        return [b for b in self.blocks if isinstance(b, TableBlock)]

    @property
    def pairs(self) -> dict[str, str]:
        """Pares rotulo e valor encontrados em paragrafos e em tabelas de duas colunas.

        A primeira ocorrencia de cada rotulo vence, porque documentos costumam
        repetir termos no corpo do texto depois de ja terem sido definidos no topo.
        """
        found: dict[str, str] = {}

        for block in self.blocks:
            if isinstance(block, TextBlock):
                pair = _split_pair(block.text)
                if pair:
                    found.setdefault(pair[0], pair[1])
                continue

            if _is_data_table(block):
                continue

            for row in block.rows:
                cells = [cell for cell in row if cell]
                if len(cells) == 2 and cells[0] and cells[1]:
                    found.setdefault(normalize_label(cells[0]), cells[1])

        return found


def read_docx(path: str | Path) -> DocxContent:
    """Le o arquivo e devolve paragrafos, tabelas e hash de rastreabilidade."""
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise DocumentError(f"arquivo nao encontrado: {file_path}")
    if file_path.suffix.lower() != ".docx":
        raise DocumentError(
            f"extensao {file_path.suffix or 'ausente'} nao suportada. "
            "Salve o documento como .docx, o formato .doc antigo nao e lido"
        )

    raw = file_path.read_bytes()
    content = DocxContent(path=file_path, sha256=hashlib.sha256(raw).hexdigest())

    from docx import Document
    from docx.document import Document as DocumentType
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document: DocumentType = Document(str(file_path))
    except Exception as exc:  # pragma: no cover - depende do arquivo do usuario
        raise DocumentError(f"nao foi possivel abrir {file_path.name}: {exc}") from exc

    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            paragraph = Paragraph(child, document)
            text = _clean(paragraph.text)
            if text:
                estilo = paragraph.style.name if paragraph.style is not None else ""
                content.blocks.append(TextBlock(text=text, style=estilo or ""))
        elif child.tag == qn("w:tbl"):
            table = Table(child, document)
            rows = tuple(tuple(_clean(cell.text) for cell in row.cells) for row in table.rows)
            if any(any(cell for cell in row) for row in rows):
                content.blocks.append(TableBlock(rows=rows))

    if not content.blocks:
        raise DocumentError(
            f"{file_path.name} nao tem texto legivel. Se o conteudo for imagem "
            "escaneada, gere um documento com texto antes de processar"
        )

    return content


def normalize_label(text: str) -> str:
    """Reduz um rotulo a forma comparavel, sem acento, caixa nem pontuacao final."""
    import unicodedata

    stripped = unicodedata.normalize("NFKD", text.strip().lower())
    without_accent = "".join(c for c in stripped if not unicodedata.combining(c))
    return re.sub(r"[\s:\-\u2013.]+$", "", without_accent).strip()


def _split_pair(text: str) -> tuple[str, str] | None:
    """Separa 'Rotulo: valor' respeitando o separador que aparecer primeiro."""
    for separator in PAIR_SEPARATORS:
        head, found, tail = text.partition(separator)
        if not found:
            continue
        label, value = head.strip(), tail.strip()
        # Um rotulo longo quase sempre e frase corrida com dois pontos no meio.
        if label and value and len(label) <= 60:
            return normalize_label(label), value
    return None


def _is_data_table(block: TableBlock) -> bool:
    """Tabela de dados, com cabecalho e linhas, em vez de pares rotulo e valor.

    O sinal e a primeira coluna: em tabela de rotulos ela traz nomes de campo, e
    em tabela de dados traz o proprio dado, como o ano em "Cost Per Year". Sem
    essa distincao o cabecalho vira um campo chamado "year" com valor "Value", e
    cada linha vira um campo com nome de ano.
    """
    body = block.body
    if not body:
        return False
    return all(row and _looks_numeric(row[0]) for row in body)


def _looks_numeric(text: str) -> bool:
    """Texto formado so por numero, com pontuacao de data ou de valor."""
    return (
        bool(text) and bool(re.fullmatch(r"[\d.,/\-\s]+", text)) and any(c.isdigit() for c in text)
    )


def _clean(text: str) -> str:
    """Normaliza espacos e remove caracteres invisiveis do Word."""
    return re.sub(r"[\s\u00a0]+", " ", text or "").strip()
