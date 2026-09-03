"""Testes do modelo de dominio."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from ariba_po.models import LineItem, Requisition, Supplier


def test_total_soma_os_itens(requisition: Requisition) -> None:
    """O total da requisicao e a soma das linhas."""
    assert requisition.total == Decimal("65124.00")


def test_moeda_unica_por_requisicao() -> None:
    """O Ariba nao aceita moedas diferentes na mesma requisicao."""
    with pytest.raises(ValidationError, match="moedas diferentes"):
        Requisition(
            title="Compra mista",
            requester_email="compras@empresa.com",
            supplier=Supplier(name="ACME"),
            line_items=[
                LineItem(description="Item BRL", quantity=1, unit_price=10, currency="BRL"),
                LineItem(description="Item USD", quantity=1, unit_price=10, currency="USD"),
            ],
        )


def test_quantidade_precisa_ser_positiva() -> None:
    """Quantidade zero ou negativa e rejeitada na entrada."""
    with pytest.raises(ValidationError):
        LineItem(description="Item", quantity=0, unit_price=10)


def test_cnpj_fica_apenas_com_digitos() -> None:
    """A formatacao do CNPJ e removida na normalizacao."""
    supplier = Supplier(name="ACME", tax_id="12.345.678/0001-90")
    assert supplier.tax_id == "12345678000190"
