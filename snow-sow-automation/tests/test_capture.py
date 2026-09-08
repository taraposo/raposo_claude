"""Testes do rascunho de mapa de campos a partir da captura da tela."""

from __future__ import annotations

import pytest

from snow_sow.capture import build_field_map_draft
from snow_sow.errors import FieldMapError

CAPTURA = {
    "url": "https://empresa.service-now.com/sow.do",
    "frame": "gsft_main",
    "elements": [
        {
            "tag": "input",
            "type": "text",
            "id": "sow_title",
            "label": "Titulo",
            "selector": "#sow_title",
            "required": True,
        },
        {
            "tag": "input",
            "type": "text",
            "id": "sys_display.sow.vendor",
            "label": "Fornecedor",
            "selector": "#sys_display.sow.vendor",
            "required": True,
        },
        {
            "tag": "input",
            "type": "text",
            "id": "sow_start",
            "label": "Data de inicio",
            "selector": "#sow_start",
        },
        {
            "tag": "textarea",
            "type": None,
            "id": "sow_scope",
            "label": "Escopo",
            "selector": "#sow_scope",
        },
        {
            "tag": "select",
            "type": None,
            "id": "sow_currency",
            "label": "Moeda",
            "selector": "#sow_currency",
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
            "id": "sysverb_insert",
            "text": "Enviar",
            "selector": "#sysverb_insert",
        },
    ],
}


def test_reconhece_campos_e_tipos() -> None:
    """Rotulo define o nome canonico, tag e id definem o tipo."""
    rascunho = build_field_map_draft(CAPTURA)
    por_nome = {campo["canonical"]: campo for campo in rascunho["fields"]}

    assert por_nome["title"]["widget"] == "text"
    assert por_nome["title"]["required"] is True
    assert por_nome["scope"]["widget"] == "textarea"
    assert por_nome["currency"]["widget"] == "select"
    assert por_nome["start_date"]["widget"] == "date"


def test_campo_de_referencia_sai_do_padrao_do_servicenow() -> None:
    """O id sys_display.<tabela>.<campo> identifica campo de referencia."""
    rascunho = build_field_map_draft(CAPTURA)
    fornecedor = next(c for c in rascunho["fields"] if c["canonical"] == "vendor_name")

    assert fornecedor["widget"] == "reference"


def test_encontra_envio_e_anexo() -> None:
    """Botao de envio pelo texto, input de anexo pelo type."""
    rascunho = build_field_map_draft(CAPTURA)

    assert rascunho["submit"]["selector"] == "#sysverb_insert"
    assert rascunho["attachment_input"]["selector"] == "#attachFile"
    assert rascunho["frame"] == "gsft_main"


def test_captura_vazia_e_recusada() -> None:
    """Captura feita fora do iframe volta vazia, e o erro precisa ser claro."""
    with pytest.raises(FieldMapError, match="nenhum elemento"):
        build_field_map_draft({"url": "x", "elements": []})
