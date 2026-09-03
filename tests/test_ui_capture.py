"""Testes do casamento entre a captura da tela e os papeis do conector de UI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ariba_po.ui_capture import Capture, CapturedElement, build_selector_map

FIXTURE = Path(__file__).parent / "fixtures" / "captura-exemplo.json"


@pytest.fixture
def capture() -> Capture:
    """Captura de uma tela do Guided Buying em portugues."""
    return Capture.model_validate(json.loads(FIXTURE.read_text(encoding="utf-8")))


def test_reconhece_os_campos_da_tela(capture: Capture) -> None:
    """Rotulo em portugues casa com o papel esperado pelo conector."""
    draft = build_selector_map(capture)

    assert draft.mapping["supplier"] == '[data-testid="supplier-input"]'
    assert draft.mapping["cost_center"] == 'input[name="costCenter"]'
    assert draft.mapping["item_quantity"] == 'input[name="qty"]'
    assert draft.mapping["item_price"] == 'input[name="unitPrice"]'
    assert draft.mapping["add_item"] == '[data-testid="add-line-item"]'
    assert draft.mapping["submit_requisition"] == '[data-testid="submit-request"]'


def test_senha_usa_o_tipo_do_campo(capture: Capture) -> None:
    """O campo de senha e identificado pelo type, nao so pelo rotulo."""
    draft = build_selector_map(capture)
    assert draft.mapping["login_password"] == 'input[name="Password"]'


def test_papel_ausente_vira_pendencia(capture: Capture) -> None:
    """O numero da requisicao so aparece depois do envio, entao fica pendente."""
    draft = build_selector_map(capture)

    assert "requisition_id" in draft.unmatched
    assert not draft.complete


def test_rotulo_em_ingles_tambem_casa() -> None:
    """O locale da tela varia por usuario, entao as duas linguas sao aceitas."""
    capture = Capture(
        elements=[
            CapturedElement(tag="input", label="Supplier", selector="#supplier"),
            CapturedElement(tag="input", label="Cost Center", selector="#cc"),
        ]
    )
    draft = build_selector_map(capture)

    assert draft.mapping["supplier"] == "#supplier"
    assert draft.mapping["cost_center"] == "#cc"


def test_botao_nao_e_confundido_com_campo() -> None:
    """Um botao escrito Fornecedor nao pode virar o campo de fornecedor."""
    capture = Capture(
        elements=[CapturedElement(tag="button", text="Fornecedor", selector="#botao")]
    )
    draft = build_selector_map(capture)

    assert "supplier" in draft.unmatched
