"""Teste da automacao contra um ServiceNow de mentira.

Nao da para testar contra a instancia real, mas da para testar o que costuma
quebrar: a troca para o iframe gsft_main, o campo de referencia que exige
escolher a sugestao, o campo escondido atras de uma aba, o anexo em input
escondido, a leitura do numero gerado e a separacao entre gravar e enviar
para revisao.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.conftest import FIXTURES, Browser

from snow_sow.config import Settings
from snow_sow.errors import MissingRequiredField
from snow_sow.fieldmap import load_field_map

pytestmark = pytest.mark.navegador

NOME = "u_sow_contracts.u_sow_name"
FORNECEDOR = "sys_display.u_sow_contracts.u_vendor"
DESCRICAO = "u_sow_contracts.u_description"

VALORES = {
    "sow_name": "Implementation of the procurement portal",
    "vendor": "ACME Consulting",
    "start_date": "2026-10-01",
    "currency": "USD",
    "sow_total_value": "480000.00",
    "personal_data": "sim",
    "description": "Requirements gathering.\nPortal implementation.",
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
    assert form.driver.find_elements(By.ID, NOME) == []

    assert form.enter_form_context() is True
    assert form.driver.find_elements(By.ID, NOME) != []


def test_preenche_todos_os_tipos_de_campo(form) -> None:
    """Texto, referencia, data, lista, caixa de selecao e area de texto."""
    from selenium.webdriver.common.by import By

    report = form.fill(VALORES)

    assert report.ok, report.failed
    assert set(report.filled) == set(VALORES)

    achar = form.driver.find_element
    assert achar(By.ID, NOME).get_attribute("value") == VALORES["sow_name"]
    assert achar(By.ID, "u_sow_contracts.u_start_date").get_attribute("value") == "2026-10-01"
    assert achar(By.ID, "u_sow_contracts.u_sow_total_value").get_attribute("value") == "480000.00"
    assert (
        achar(By.ID, "u_sow_contracts.u_sow_total_value_currency").get_attribute("value") == "USD"
    )
    assert achar(By.ID, "u_sow_contracts.u_personal_data").is_selected() is True
    assert "Portal implementation" in achar(By.ID, DESCRICAO).get_attribute("value")


def test_campo_de_referencia_escolhe_a_sugestao(form) -> None:
    """Digitar nao basta: o ServiceNow so aceita o valor escolhido na lista."""
    from selenium.webdriver.common.by import By

    form.fill(VALORES)
    escolhido = form.driver.find_element(By.ID, FORNECEDOR).get_attribute("value")

    assert escolhido == "ACME Consulting LTDA"


def test_campo_em_aba_so_aceita_texto_depois_de_abrir_a_aba(form) -> None:
    """Com tabbed.forms o campo existe no DOM mas fica escondido.

    O mapa declara a aba em 'activate'. Sem esse clique o Selenium recusa
    digitar em elemento invisivel, entao a prova e a aba estar fechada antes
    e o texto ter entrado depois.
    """
    from selenium.webdriver.common.by import By

    assert form.driver.find_element(By.ID, DESCRICAO).is_displayed() is False

    report = form.fill(VALORES)

    assert "description" in report.filled
    assert form.driver.find_element(By.ID, DESCRICAO).is_displayed() is True


def test_campo_sem_valor_no_documento_e_pulado(form) -> None:
    """O que o documento nao trouxe fica em branco, nao vira erro."""
    report = form.fill(
        {
            "sow_name": "Somente o essencial",
            "vendor": "ACME",
            "description": "Escopo resumido.",
        }
    )

    assert report.ok
    assert "start_date" in report.skipped
    assert "sow_total_value" in report.skipped


def test_obrigatorio_ausente_barra_antes_de_digitar(form) -> None:
    """Faltando obrigatorio, nada e digitado na tela."""
    from selenium.webdriver.common.by import By

    with pytest.raises(MissingRequiredField, match="Vendor"):
        form.fill({"sow_name": "Sem fornecedor"})

    assert form.driver.find_element(By.ID, NOME).get_attribute("value") == ""


def test_anexa_documento_em_input_escondido(form, sow_docx: Path) -> None:
    """O input de anexo do ServiceNow fica escondido e recebe o caminho direto."""
    from selenium.webdriver.common.by import By

    assert form.attach(sow_docx) is True
    enviado = form.driver.find_element(By.ID, "attachFile").get_attribute("value")

    assert enviado.endswith("sow-exemplo.docx")


def test_gravar_devolve_o_numero_do_registro(form) -> None:
    """O numero e a prova de que o registro nasceu."""
    form.fill(VALORES)

    assert form.save() == "SOW0055347"


def test_gravar_nao_envia_para_revisao(form) -> None:
    """Gravar deixa o SOW em rascunho: a aprovacao so sai quando alguem pede."""
    from selenium.webdriver.common.by import By

    form.fill(VALORES)
    form.save()

    estado = form.driver.find_element(By.ID, "u_sow_contracts.u_state")
    assert estado.get_attribute("value") == "Draft"


def test_enviar_para_revisao_e_uma_acao_a_parte(form) -> None:
    """Botao proprio, chamada propria, e so ai a cadeia de aprovacao anda."""
    from selenium.webdriver.common.by import By

    form.fill(VALORES)
    form.save()
    form.submit_for_review()

    estado = form.driver.find_element(By.ID, "u_sow_contracts.u_state")
    assert estado.get_attribute("value") == "Review"
