"""Testes do mapa de seletores do conector de navegador."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ariba_po.connectors.ui_playwright import REQUIRED_SELECTORS, UiSelectors
from ariba_po.errors import ConnectorError


def test_arquivo_ausente_explica_o_que_fazer(tmp_path: Path) -> None:
    """Sem o mapa de seletores o conector aponta a documentacao."""
    with pytest.raises(ConnectorError, match="docs/conector-ui.md"):
        UiSelectors.load(tmp_path / "ui_selectors.json")


def test_mapa_incompleto_lista_as_chaves_faltantes(tmp_path: Path) -> None:
    """O erro diz exatamente quais seletores faltam."""
    path = tmp_path / "ui_selectors.json"
    path.write_text(json.dumps({"login_user": "#user"}), encoding="utf-8")

    with pytest.raises(ConnectorError, match="login_password"):
        UiSelectors.load(path)


def test_mapa_completo_e_aceito(tmp_path: Path) -> None:
    """Com todas as chaves o mapa carrega e responde por chave."""
    path = tmp_path / "ui_selectors.json"
    path.write_text(json.dumps({key: f"#{key}" for key in REQUIRED_SELECTORS}), encoding="utf-8")

    selectors = UiSelectors.load(path)
    assert selectors["submit_requisition"] == "#submit_requisition"
