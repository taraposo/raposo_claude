"""Testes do mapa de campos."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from snow_sow.errors import FieldMapError
from snow_sow.fieldmap import Widget, load_field_map

FIXTURE = Path(__file__).parent / "fixtures" / "sow_fields_teste.json"


def test_carrega_o_mapa_de_exemplo() -> None:
    """O mapa de teste representa a tela classica de u_sow_contracts."""
    mapa = load_field_map(FIXTURE)

    assert mapa.frame == "gsft_main"
    assert mapa.by_canonical["vendor"].widget is Widget.REFERENCE
    assert mapa.by_canonical["vendor"].option_selector == ".ac_row"
    assert set(mapa.required_names) == {"sow_name", "vendor", "description"}


def test_campo_em_aba_declara_o_que_clicar_antes() -> None:
    """Com formulario em abas o campo so fica visivel depois de abrir a aba."""
    mapa = load_field_map(FIXTURE)
    descricao = mapa.by_canonical["description"]

    assert descricao.activate is not None
    assert descricao.activate.selector == "#tab_description"


def test_gravar_e_enviar_para_revisao_sao_botoes_diferentes() -> None:
    """Enviar para revisao dispara aprovacao, entao nao pode se confundir com gravar."""
    mapa = load_field_map(FIXTURE)

    assert mapa.save is not None
    assert mapa.submit_for_review is not None
    assert mapa.save.selector != mapa.submit_for_review.selector


def test_obrigatorio_sem_valor_e_apontado() -> None:
    """A checagem roda antes de abrir o navegador."""
    mapa = load_field_map(FIXTURE)

    completo = {"sow_name": "x", "vendor": "ACME", "description": "escopo"}
    assert mapa.missing_required(completo) == []
    assert mapa.missing_required({"sow_name": "x", "description": "d"}) == ["vendor"]
    assert mapa.missing_required({**completo, "vendor": ""}) == ["vendor"]


def test_rotulo_amigavel_com_reserva() -> None:
    """Sem rotulo declarado, o nome canonico serve."""
    mapa = load_field_map(FIXTURE)

    assert mapa.label_for("vendor") == "Vendor"
    assert mapa.label_for("inexistente") == "inexistente"


def test_arquivo_ausente_aponta_a_documentacao(tmp_path: Path) -> None:
    """Sem o mapa o projeto nao roda, e o erro precisa dizer para onde ir."""
    with pytest.raises(FieldMapError, match="docs/mapear-campos.md"):
        load_field_map(tmp_path / "sow_fields.json")


def test_canonico_repetido_e_recusado(tmp_path: Path) -> None:
    """Dois campos com o mesmo nome canonico tornam o mapa ambiguo."""
    caminho = tmp_path / "sow_fields.json"
    caminho.write_text(
        json.dumps(
            {
                "fields": [
                    {"canonical": "sow_name", "selector": "#a"},
                    {"canonical": "sow_name", "selector": "#b"},
                ]
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(FieldMapError, match="repetidos"):
        load_field_map(caminho)


def test_json_invalido_e_recusado(tmp_path: Path) -> None:
    """Arquivo quebrado precisa falhar dizendo que e JSON, nao estourar depois."""
    caminho = tmp_path / "sow_fields.json"
    caminho.write_text("{ isso nao e json", encoding="utf-8")

    with pytest.raises(FieldMapError, match="JSON"):
        load_field_map(caminho)
