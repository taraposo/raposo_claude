"""Teste da automacao contra um ServiceNow de mentira.

Nao da para testar contra a instancia real, mas da para testar o que costuma
quebrar: a troca para o iframe gsft_main, o campo de referencia que exige
escolher a sugestao, o anexo em input escondido e a leitura do numero gerado.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import FIXTURES, Browser

from snow_sow.config import Settings
from snow_sow.errors import MissingRequiredField
from snow_sow.fieldmap import load_field_map

pytestmark = pytest.mark.navegador

VALORES = {
    "title": "Implantacao do portal de compras",
    "vendor_name": "ACME Consultoria",
    "start_date": "01/10/2026",
    "scope": "Levantamento de requisitos.\nImplantacao do portal.",
    "currency": "USD",
    "urgente": "sim",
}


@pytest.fixture
def form(settings: Settings, browser: Browser | None):
    """Abre a casca com iframe e entra no contexto do formulario."""
    if browser is None:
        pytest.skip("nenhum Chromium encontrado neste ambiente")

    from snow_sow.driver import build_driver
    from snow_sow.snow import SowForm

    settings.chrome_binary = browser.binary
    settings.chromedriver = browser.driver

    driver = build_driver(settings, headless=True)
    try:
        pagina = SowForm(driver, load_field_map(settings.field_map_path), settings)
        pagina.open((FIXTURES / "snow_shell.html").resolve().as_uri())
        yield pagina
    finally:
        driver.quit()


def test_entra_no_iframe_do_formulario(form) -> None:
    """Sem trocar de contexto nenhum campo do formulario existe."""
    from selenium.webdriver.common.by import By

    form.driver.switch_to.default_content()
    assert form.driver.find_elements(By.ID, "sow_title") == []

    assert form.enter_form_context() is True
    assert form.driver.find_elements(By.ID, "sow_title") != []


def test_preenche_todos_os_tipos_de_campo(form) -> None:
    """Texto, referencia, data, area de texto, lista e caixa de selecao."""
    from selenium.webdriver.common.by import By

    report = form.fill(VALORES)

    assert report.ok, report.failed
    assert set(report.filled) == set(VALORES)

    achar = form.driver.find_element
    assert achar(By.ID, "sow_title").get_attribute("value") == VALORES["title"]
    assert achar(By.ID, "sow_start").get_attribute("value") == "01/10/2026"
    assert "Implantacao do portal" in achar(By.ID, "sow_scope").get_attribute("value")
    assert achar(By.ID, "sow_currency").get_attribute("value") == "USD"
    assert achar(By.ID, "sow_urgent").is_selected() is True


def test_campo_de_referencia_escolhe_a_sugestao(form) -> None:
    """Digitar nao basta: o ServiceNow so aceita o valor escolhido na lista."""
    from selenium.webdriver.common.by import By

    form.fill(VALORES)
    escolhido = form.driver.find_element(By.ID, "sys_display.sow.vendor").get_attribute("value")

    assert escolhido == "ACME Consultoria LTDA"


def test_campo_sem_valor_no_documento_e_pulado(form) -> None:
    """O que o documento nao trouxe fica em branco, nao vira erro."""
    report = form.fill({"title": "Somente o titulo", "vendor_name": "ACME"})

    assert report.ok
    assert "scope" in report.skipped


def test_obrigatorio_ausente_barra_antes_de_digitar(form) -> None:
    """Faltando obrigatorio, nada e digitado na tela."""
    from selenium.webdriver.common.by import By

    with pytest.raises(MissingRequiredField, match="Fornecedor"):
        form.fill({"title": "Sem fornecedor"})

    assert form.driver.find_element(By.ID, "sow_title").get_attribute("value") == ""


def test_anexa_documento_em_input_escondido(form, sow_docx: Path) -> None:
    """O input de anexo do ServiceNow fica escondido e recebe o caminho direto."""
    from selenium.webdriver.common.by import By

    assert form.attach(sow_docx) is True
    enviado = form.driver.find_element(By.ID, "attachFile").get_attribute("value")

    assert enviado.endswith("sow-exemplo.docx")


def test_envio_devolve_o_numero_do_registro(form) -> None:
    """O numero e a prova de que o registro nasceu."""
    form.fill(VALORES)

    assert form.submit() == "SOW0012345"
