"""Camada de entrada: le PDF ou Word e devolve uma requisicao estruturada."""

from ariba_po.ingest.base import Extractor, LoadedDocument
from ariba_po.ingest.loaders import load_document

__all__ = ["Extractor", "LoadedDocument", "load_document"]
