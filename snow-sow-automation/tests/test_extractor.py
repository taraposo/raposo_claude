"""Testes da extracao do SOW."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from snow_sow.errors import ExtractionError
from snow_sow.ingest import extract_sow, read_docx


def test_extrai_o_nucleo_do_documento(sow_docx: Path) -> None:
    """Campos com rotulo conhecido viram o nucleo tipado."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.title == "Implantacao do portal de compras"
    assert sow.vendor_name == "ACME Consultoria"
    assert sow.project_name == "Portal de Compras 2026"
    assert sow.cost_center == "CC-1042"
    assert sow.start_date == date(2026, 10, 1)
    assert sow.end_date == date(2027, 3, 31)
    assert sow.total_value == Decimal("480000.00")
    assert sow.currency == "BRL"
    assert sow.contract_reference == "CT-2026-118"


def test_escopo_vem_do_texto_apos_o_titulo(sow_docx: Path) -> None:
    """O escopo nao tem rotulo proprio, ele e a secao inteira."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.scope is not None
    assert "Levantamento de requisitos" in sow.scope
    assert "integracao com o ERP" in sow.scope
    # A secao seguinte nao pode vazar para dentro do escopo.
    assert "Documento de requisitos" not in sow.scope


def test_entregas_vem_da_tabela(sow_docx: Path) -> None:
    """A tabela de entregas e lida pelo cabecalho, nao pela posicao."""
    entregas = extract_sow(read_docx(sow_docx)).deliverables

    assert len(entregas) == 3
    assert entregas[0].description == "Documento de requisitos"
    assert entregas[0].due_date == date(2026, 11, 30)
    assert entregas[2].amount == Decimal("160000.00")


def test_rotulo_desconhecido_vira_extra(sow_docx: Path) -> None:
    """O que o nucleo nao previu nao se perde, vai para extras."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.extras["sla_de_atendimento"] == "8 horas"


def test_form_values_achata_o_sow(sow_docx: Path) -> None:
    """O formulario recebe texto, entao data e valor saem formatados."""
    valores = extract_sow(read_docx(sow_docx)).form_values()

    assert valores["start_date"] == "01/10/2026"
    assert valores["total_value"] == "480000.00"
    assert valores["deliverables"].count("\n") == 2
    assert "requester_email" in valores


def test_padroes_entram_quando_o_documento_cala(tmp_path: Path) -> None:
    """Solicitante e centro de custo podem vir da configuracao."""
    from docx import Document

    documento = Document()
    documento.add_paragraph("Titulo: Servico avulso")
    documento.add_paragraph("Fornecedor: ACME")
    caminho = tmp_path / "curto.docx"
    documento.save(str(caminho))

    sow = extract_sow(
        read_docx(caminho),
        default_requester="compras@empresa.com",
        default_cost_center="CC-0001",
    )

    assert sow.requester_email == "compras@empresa.com"
    assert sow.cost_center == "CC-0001"


def test_documento_sem_titulo_falha(tmp_path: Path) -> None:
    """Sem titulo nao da para abrir um SOW."""
    from docx import Document

    documento = Document()
    documento.add_paragraph("um texto corrido qualquer, sem rotulo nenhum, apenas prosa.")
    caminho = tmp_path / "sem-titulo.docx"
    documento.save(str(caminho))

    with pytest.raises(ExtractionError, match="titulo"):
        extract_sow(read_docx(caminho))


def test_vigencia_invertida_e_barrada(tmp_path: Path) -> None:
    """Fim antes do inicio quase sempre e erro de leitura, nao intencao."""
    from docx import Document
    from pydantic import ValidationError

    documento = Document()
    documento.add_paragraph("Titulo: Servico")
    documento.add_paragraph("Data de inicio: 01/10/2026")
    documento.add_paragraph("Data de termino: 01/09/2026")
    caminho = tmp_path / "invertido.docx"
    documento.save(str(caminho))

    with pytest.raises(ValidationError, match="vigencia invertida"):
        extract_sow(read_docx(caminho))


def test_valor_da_entrega_sai_no_formato_brasileiro(sow_docx: Path) -> None:
    """A lista de entregas e lida por pessoas, entao segue o padrao daqui."""
    entregas = extract_sow(read_docx(sow_docx)).form_values()["deliverables"]

    assert "80.000,00" in entregas
    assert "240.000,00" in entregas
