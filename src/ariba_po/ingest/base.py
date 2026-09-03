"""Contratos da camada de entrada."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from ariba_po.models import Requisition


@dataclass(slots=True)
class LoadedDocument:
    """Documento lido do disco, pronto para ser interpretado."""

    path: Path
    media_type: str
    sha256: str
    text: str | None = None
    pdf_bytes: bytes | None = None
    page_count: int | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def is_pdf(self) -> bool:
        """Indica se o documento pode ser enviado como PDF nativo."""
        return self.media_type == "application/pdf" and self.pdf_bytes is not None


@runtime_checkable
class Extractor(Protocol):
    """Transforma um documento em uma requisicao.

    Existem duas implementacoes: uma baseada em Claude, que lida com layout livre,
    e uma heuristica, que cobre formularios padronizados sem custo de API.
    """

    name: str

    def extract(self, document: LoadedDocument) -> Requisition:
        """Devolve a requisicao encontrada no documento."""
        ...
