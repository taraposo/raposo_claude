"""Criacao do navegador controlado.

A sessao SSO vive no perfil do Chrome, em disco. O robo nunca digita senha: o
login e feito uma vez a mao, com o comando login, e as execucoes seguintes
reaproveitam esse perfil. E por isso que a pasta do perfil esta no .gitignore,
ela guarda cookies de autenticacao.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from snow_sow.config import Settings
from snow_sow.errors import AutomationError

if TYPE_CHECKING:  # pragma: no cover - apenas para tipagem
    from selenium.webdriver.chrome.webdriver import WebDriver

BASE_ARGUMENTS = (
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    # O ServiceNow reclama do banner de automacao em algumas versoes do Chrome.
    "--disable-blink-features=AutomationControlled",
)


def build_driver(settings: Settings, headless: bool | None = None) -> WebDriver:
    """Sobe o Chrome com o perfil persistente da sessao."""
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
    except ImportError as exc:  # pragma: no cover - depende da instalacao
        raise AutomationError("selenium nao instalado. Rode: pip install -e '.[dev]'") from exc

    options = Options()
    for argument in BASE_ARGUMENTS:
        options.add_argument(argument)
    options.add_argument(f"--window-size={settings.window_size}")

    profile = Path(settings.profile_dir).expanduser().resolve()
    profile.mkdir(parents=True, exist_ok=True)
    options.add_argument(f"--user-data-dir={profile}")

    if settings.chrome_binary:
        options.binary_location = str(Path(settings.chrome_binary).expanduser())

    usar_headless = settings.headless if headless is None else headless
    if usar_headless:
        options.add_argument("--headless=new")

    service = Service(executable_path=str(settings.chromedriver)) if settings.chromedriver else None

    try:
        return webdriver.Chrome(options=options, service=service)
    except Exception as exc:  # pragma: no cover - depende do ambiente
        raise AutomationError(
            f"nao foi possivel iniciar o Chrome: {exc}. "
            "Confira SNOW_CHROME_BINARY e SNOW_CHROMEDRIVER no .env"
        ) from exc


def session_looks_valid(driver: WebDriver, url: str) -> bool:
    """Heuristica simples de sessao viva: a tela de login nao apareceu.

    Serve para dar uma mensagem util em vez de falhar so quando nenhum campo do
    formulario for encontrado.
    """
    from selenium.webdriver.common.by import By

    if "login" in driver.current_url.lower() and "login" not in url.lower():
        return False
    return not driver.find_elements(By.CSS_SELECTOR, "#user_name, input[name='user_name']")
