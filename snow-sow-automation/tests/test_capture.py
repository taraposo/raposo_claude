"""Testes do rascunho de mapa de campos a partir da captura da tela."""

from __future__ import annotations

import pytest

from snow_sow.capture import build_field_map_draft
from snow_sow.errors import FieldMapError

CAPTURA = {
    "url": "https://empresa.service-now.com/u_sow_contracts.do",
    "frame": "gsft_main",
    "elements": [
        {
            "tag": "input",
            "type": "text",
            "id": "u_sow_contracts.u_sow_name",
            "label": "SOW Name",
            "selector": "#u_sow_contracts.u_sow_name",
            "required": True,
        },
        {
            "tag": "input",
            "type": "text",
            "id": "sys_display.u_sow_contracts.u_vendor",
            "label": "Vendor",
            "selector": "#sys_display.u_sow_contracts.u_vendor",
            "required": True,
        },
        {
            "tag": "input",
            "type": "text",
            "id": "u_sow_contracts.u_start_date",
            "label": "Start Date",
            "selector": "#u_sow_contracts.u_start_date",
        },
        {
            "tag": "textarea",
            "type": None,
            "id": "u_sow_contracts.u_description",
            "label": "Description",
            "selector": "#u_sow_contracts.u_description",
            "required": True,
        },
        {
            "tag": "select",
            "type": None,
            "id": "u_sow_contracts.u_currency",
            "label": "Currency",
            "selector": "#u_sow_contracts.u_currency",
        },
        {
            "tag": "input",
            "type": "file",
            "id": "attachFile",
            "label": None,
            "selector": "#attachFile",
        },
        {
            "tag": "button",
            "type": None,
            "id": "sysverb_update",
            "text": "Save",
            "selector": "#sysverb_update",
        },
        {
            "tag": "button",
            "type": None,
            "id": "submit_review",
            "text": "Submit For Review",
            "selector": "#submit_review",
        },
    ],
}


def test_reconhece_campos_e_tipos() -> None:
    """Rotulo define o nome canonico, tag e id definem o tipo."""
    rascunho = build_field_map_draft(CAPTURA)
    por_nome = {campo["canonical"]: campo for campo in rascunho["fields"]}

    assert por_nome["sow_name"]["widget"] == "text"
    assert por_nome["sow_name"]["required"] is True
    assert por_nome["description"]["widget"] == "textarea"
    assert por_nome["currency"]["widget"] == "select"
    assert por_nome["start_date"]["widget"] == "date"


def test_campo_de_referencia_sai_do_padrao_do_servicenow() -> None:
    """O id sys_display.<tabela>.<campo> identifica campo de referencia."""
    rascunho = build_field_map_draft(CAPTURA)
    fornecedor = next(c for c in rascunho["fields"] if c["canonical"] == "vendor")

    assert fornecedor["widget"] == "reference"


def test_separa_gravar_de_enviar_para_revisao() -> None:
    """Confundir os dois dispararia aprovacao sem ninguem pedir."""
    rascunho = build_field_map_draft(CAPTURA)

    assert rascunho["save"]["selector"] == "#sysverb_update"
    assert rascunho["submit_for_review"]["selector"] == "#submit_review"
    assert rascunho["attachment_input"]["selector"] == "#attachFile"
    assert rascunho["frame"] == "gsft_main"


def test_captura_vazia_e_recusada() -> None:
    """Captura feita fora do iframe volta vazia, e o erro precisa ser claro."""
    with pytest.raises(FieldMapError, match="nenhum elemento"):
        build_field_map_draft({"url": "x", "elements": []})
