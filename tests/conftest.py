"""Fixtures compartilhadas."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from ariba_po.config import ConnectorKind, Settings
from ariba_po.models import Accounting, LineItem, Requisition, Supplier

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "samples"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Configuracao isolada, sem ler o .env do desenvolvedor."""
    return Settings(
        _env_file=None,
        ARIBA_CONNECTOR=ConnectorKind.DRY_RUN,
        ARIBA_REALM="realm-teste",
        ARIBA_API_KEY="key-teste",
        ARIBA_CLIENT_ID="client-teste",
        ARIBA_CLIENT_SECRET="secret-teste",
        ARIBA_BASE_URL="https://openapi.ariba.test",
        ARIBA_OAUTH_URL="https://openapi.ariba.test/v2/oauth/token",
        ARIBA_DEFAULT_REQUESTER="compras@empresa.com",
        ARIBA_DEFAULT_COST_CENTER="CC-0001",
    )


@pytest.fixture
def requisition() -> Requisition:
    """Requisicao valida de referencia."""
    return Requisition(
        title="Notebooks para engenharia",
        requester_email="ticoraposo@gmail.com",
        supplier=Supplier(name="ACME Tecnologia Ltda", ariba_supplier_id="SUP-004512"),
        line_items=[
            LineItem(
                description="Notebook Dell Latitude 5450",
                quantity=Decimal("8"),
                unit_price=Decimal("7250.00"),
            ),
            LineItem(
                description="Dock station USB-C",
                quantity=Decimal("8"),
                unit_price=Decimal("890.50"),
            ),
        ],
        accounting=Accounting(cost_center="CC-1042", company_code="BR01"),
        extraction_confidence=0.9,
    )


@pytest.fixture
def sample_document() -> Path:
    """Formulario padrao usado pelo extrator heuristico."""
    return SAMPLE_DIR / "requisicao-exemplo.txt"
