"""Testes das regras de negocio."""

from __future__ import annotations

from ariba_po.config import Settings
from ariba_po.models import Requisition
from ariba_po.validation import Severity, validate


def test_requisicao_completa_passa(requisition: Requisition, settings: Settings) -> None:
    """Uma requisicao bem preenchida nao gera erro."""
    report = validate(requisition, settings)
    assert report.ok
    assert not report.errors


def test_centro_de_custo_ausente_bloqueia(requisition: Requisition, settings: Settings) -> None:
    """Sem centro de custo o Ariba rejeitaria, entao barramos antes."""
    requisition.accounting.cost_center = None
    report = validate(requisition, settings)

    assert not report.ok
    assert any(issue.field == "accounting.cost_center" for issue in report.errors)


def test_confianca_baixa_gera_aviso(requisition: Requisition, settings: Settings) -> None:
    """Confianca abaixo do minimo pede revisao, mas nao bloqueia por si so."""
    requisition.extraction_confidence = 0.4
    report = validate(requisition, settings)

    assert report.ok
    assert any(issue.field == "extraction_confidence" for issue in report.warnings)
    assert all(issue.severity is Severity.WARNING for issue in report.warnings)


def test_fornecedor_sem_id_gera_aviso(requisition: Requisition, settings: Settings) -> None:
    """Sem o ID do Ariba a busca por nome pode falhar."""
    requisition.supplier.ariba_supplier_id = None
    report = validate(requisition, settings)

    assert report.ok
    assert any(issue.field == "supplier.ariba_supplier_id" for issue in report.warnings)
