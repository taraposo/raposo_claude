"""Testes do extrator por rotulos."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from ariba_po.config import Settings
from ariba_po.errors import ExtractionError
from ariba_po.ingest.heuristic_extractor import HeuristicExtractor
from ariba_po.ingest.loaders import load_document


def test_le_o_formulario_padrao(sample_document: Path, settings: Settings) -> None:
    """Rotulos e linhas de tabela viram uma requisicao completa."""
    requisition = HeuristicExtractor(settings).extract(load_document(sample_document))

    assert requisition.title == "Notebooks para o time de engenharia"
    assert requisition.requester_email == "ticoraposo@gmail.com"
    assert requisition.supplier.name == "ACME Tecnologia Ltda"
    assert requisition.supplier.ariba_supplier_id == "SUP-004512"
    assert requisition.supplier.tax_id == "12345678000190"
    assert requisition.accounting.cost_center == "CC-1042"
    assert requisition.accounting.company_code == "BR01"
    assert requisition.external_reference == "PROP-2026-0088"
    assert len(requisition.line_items) == 3
    assert requisition.line_items[0].quantity == Decimal("8")
    assert requisition.line_items[0].unit_price == Decimal("7250")
    assert requisition.total == Decimal("66084.00")
    assert requisition.source is not None
    assert len(requisition.source.sha256) == 64


def test_ignora_a_linha_de_cabecalho(sample_document: Path, settings: Settings) -> None:
    """A linha de titulo da tabela nao vira item porque a quantidade nao e numero."""
    requisition = HeuristicExtractor(settings).extract(load_document(sample_document))
    descriptions = [item.description for item in requisition.line_items]
    assert "Descricao" not in descriptions


def test_documento_sem_itens_falha(tmp_path: Path, settings: Settings) -> None:
    """Sem itens de linha nao ha requisicao possivel."""
    document = tmp_path / "vazio.txt"
    document.write_text("Fornecedor: ACME\nSolicitante: a@b.com\n", encoding="utf-8")

    with pytest.raises(ExtractionError, match="nenhum item de linha"):
        HeuristicExtractor(settings).extract(load_document(document))
