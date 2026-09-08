"""Fixtures compartilhadas."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from snow_sow.config import Settings

FIXTURES = Path(__file__).parent / "fixtures"

# Locais onde o Chromium costuma estar. O primeiro que existir vence.
CHROME_CANDIDATES = (
    "SNOW_CHROME_BINARY",
    "/opt/pw-browsers/chromium",
    "/usr/bin/chromium",
    "/usr/bin/google-chrome",
)


@dataclass(frozen=True, slots=True)
class Browser:
    """Par navegador e driver com versoes compativeis."""

    binary: Path
    driver: Path | None


def _major(command: list[str]) -> int | None:
    """Versao principal informada por --version, ou None se nao rodar."""
    try:
        saida = subprocess.run(command, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    encontrado = re.search(r"(\d+)\.\d+", saida)
    return int(encontrado.group(1)) if encontrado else None


def _find_chrome() -> Path | None:
    """Primeiro navegador disponivel entre os caminhos conhecidos."""
    for candidato in CHROME_CANDIDATES:
        caminho = Path(os.environ[candidato]) if candidato in os.environ else Path(candidato)
        if caminho.exists():
            return caminho
    return None


def _find_driver(browser_major: int | None) -> Path | None:
    """Chromedriver com a mesma versao principal do navegador.

    Sem par compativel devolve None, e o Selenium Manager tenta resolver sozinho.
    Um driver de versao diferente falha na hora de abrir a sessao, entao e melhor
    ignora-lo do que oferece-lo.
    """
    candidatos: list[Path] = []
    if "SNOW_CHROMEDRIVER" in os.environ:
        candidatos.append(Path(os.environ["SNOW_CHROMEDRIVER"]))
    encontrado = shutil.which("chromedriver")
    if encontrado:
        candidatos.append(Path(encontrado))

    for candidato in candidatos:
        if not candidato.exists():
            continue
        if browser_major is None or _major([str(candidato), "--version"]) == browser_major:
            return candidato
    return None


@pytest.fixture(scope="session")
def browser() -> Browser | None:
    """Navegador e driver compativeis, ou None se o ambiente nao tiver."""
    binario = _find_chrome()
    if binario is None:
        return None
    return Browser(binary=binario, driver=_find_driver(_major([str(binario), "--version"])))


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Configuracao isolada, sem ler o .env do desenvolvedor."""
    return Settings(
        _env_file=None,
        SNOW_PROFILE_DIR=tmp_path / "chrome-profile",
        SNOW_FIELD_MAP=FIXTURES / "sow_fields_teste.json",
        SNOW_WAIT_SECONDS=10,
        SNOW_HEADLESS=True,
    )


@pytest.fixture
def sow_docx(tmp_path: Path) -> Path:
    """Documento Word de exemplo, montado na hora para nao versionar binario."""
    return build_sow_docx(tmp_path / "sow-exemplo.docx")


def build_sow_docx(destination: Path) -> Path:
    """Escreve um SOW com os rotulos do formulario u_sow_contracts."""
    from docx import Document

    document = Document()
    document.add_heading("Statement of Work", level=1)

    for linha in (
        "SOW Name: Implementation of the procurement portal",
        "Vendor: ACME Consulting",
        "SOW Type: Fixed Price",
        "Function: Technology",
        "SOW Owner: tiago.raposo@empresa.com",
        "Contracting Approach: Time and Materials",
        "Start Date: 2026-10-01",
        "End Date: 2027-03-31",
        "SOW Opex Value: 300,000.00",
        "SOW Capex Value: 180,000.00",
        "SOW Total Value: 480,000.00",
        "Currency: USD",
        "Budget: BUD-2026-118",
        "Commercial Approver: maria.silva@empresa.com",
        "PO Number: PO4455",
        "Vendor SOW Number: VS-99",
        "Business capability: Procurement",
        "Sla de atendimento: 8 horas",
    ):
        document.add_paragraph(linha)

    document.add_heading("Description", level=2)
    document.add_paragraph("Requirements gathering with the procurement and tax teams.")
    document.add_paragraph("Portal implementation and ERP integration.")

    document.add_heading("Cost Per Year", level=2)
    tabela = document.add_table(rows=1, cols=2)
    cabecalho = tabela.rows[0].cells
    cabecalho[0].text = "Year"
    cabecalho[1].text = "Value"
    for ano, valor in (("2026", "120,000.00"), ("2027", "360,000.00")):
        linha = tabela.add_row().cells
        linha[0].text = ano
        linha[1].text = valor

    destination.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(destination))
    return destination
