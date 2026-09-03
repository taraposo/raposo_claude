"""Leitura de PDF, Word e texto puro."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ariba_po.errors import DocumentLoadError
from ariba_po.ingest.base import LoadedDocument

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}

SUPPORTED_SUFFIXES = tuple(MEDIA_TYPES)


def load_document(path: str | Path) -> LoadedDocument:
    """Le o arquivo e devolve texto, bytes e hash de rastreabilidade."""
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise DocumentLoadError(f"arquivo nao encontrado: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix not in MEDIA_TYPES:
        raise DocumentLoadError(
            f"extensao {suffix or 'sem extensao'} nao suportada. "
            f"Use um destes formatos: {', '.join(SUPPORTED_SUFFIXES)}"
        )

    raw = file_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    media_type = MEDIA_TYPES[suffix]

    if suffix == ".pdf":
        text, pages = _read_pdf(raw, file_path)
        return LoadedDocument(
            path=file_path,
            media_type=media_type,
            sha256=digest,
            text=text,
            pdf_bytes=raw,
            page_count=pages,
        )

    if suffix == ".docx":
        return LoadedDocument(
            path=file_path,
            media_type=media_type,
            sha256=digest,
            text=_read_docx(file_path),
        )

    return LoadedDocument(
        path=file_path,
        media_type=media_type,
        sha256=digest,
        text=raw.decode("utf-8", errors="replace"),
    )


def _read_pdf(raw: bytes, file_path: Path) -> tuple[str, int]:
    """Extrai o texto do PDF. Um PDF escaneado devolve texto vazio."""
    import io

    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(raw))
    except Exception as exc:  # pragma: no cover - depende do arquivo do usuario
        raise DocumentLoadError(f"nao foi possivel ler o PDF {file_path}: {exc}") from exc

    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages).strip(), len(reader.pages)


def _read_docx(file_path: Path) -> str:
    """Extrai paragrafos e tabelas do Word, preservando a ordem de leitura."""
    from docx import Document

    try:
        document = Document(str(file_path))
    except Exception as exc:  # pragma: no cover - depende do arquivo do usuario
        raise DocumentLoadError(f"nao foi possivel ler o Word {file_path}: {exc}") from exc

    blocks: list[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                blocks.append(" | ".join(cells))

    return "\n".join(blocks).strip()
