"""Testes da traducao para o formato do Ariba."""

from __future__ import annotations

from ariba_po.config import Settings
from ariba_po.models import Requisition
from ariba_po.payloads import build_requisition_payload


def test_payload_tem_a_estrutura_esperada(requisition: Requisition, settings: Settings) -> None:
    """O corpo carrega solicitante, moeda, itens e contabilizacao."""
    payload = build_requisition_payload(requisition, settings)

    assert payload["name"] == "Notebooks para engenharia"
    assert payload["realm"] == "realm-teste"
    assert payload["preparer"]["uniqueName"] == "ticoraposo@gmail.com"
    assert payload["currency"]["uniqueName"] == "BRL"
    assert len(payload["lineItems"]) == 2

    first = payload["lineItems"][0]
    assert first["numberInCollection"] == 1
    assert first["quantity"] == 8.0
    assert first["description"]["price"]["amount"] == 7250.0
    assert first["supplier"]["uniqueName"] == "SUP-004512"
    assert first["accountings"][0]["costCenter"]["uniqueName"] == "CC-1042"
    assert first["accountings"][0]["percentage"] == 100


def test_fornecedor_sem_id_vai_pelo_nome(requisition: Requisition, settings: Settings) -> None:
    """Quando falta o ID do Ariba o payload leva apenas o nome."""
    requisition.supplier.ariba_supplier_id = None
    payload = build_requisition_payload(requisition, settings)

    assert payload["lineItems"][0]["supplier"] == {"name": "ACME Tecnologia Ltda"}
