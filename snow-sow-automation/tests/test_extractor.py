"""Testes da extracao do SOW."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from snow_sow.errors import ExtractionError
from snow_sow.ingest import extract_sow, read_docx


def test_extrai_o_nucleo_do_documento(sow_docx: Path) -> None:
    """Rotulos iguais aos da tela viram os campos do nucleo."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.sow_name == "Implementation of the procurement portal"
    assert sow.vendor == "ACME Consulting"
    assert sow.sow_type == "Fixed Price"
    assert sow.function == "Technology"
    assert sow.sow_owner == "tiago.raposo@empresa.com"
    assert sow.contracting_approach == "Time and Materials"
    assert sow.budget == "BUD-2026-118"
    assert sow.commercial_approver == "maria.silva@empresa.com"
    assert sow.po_number == "PO4455"
    assert sow.vendor_sow_number == "VS-99"
    assert sow.business_capability == "Procurement"


def test_datas_no_formato_da_instancia(sow_docx: Path) -> None:
    """A instancia usa yyyy-MM-dd, e o documento tambem."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.start_date == date(2026, 10, 1)
    assert sow.end_date == date(2027, 3, 31)


def test_valores_com_separador_americano(sow_docx: Path) -> None:
    """A instancia usa ponto decimal e virgula de milhar."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.sow_total_value == Decimal("480000.00")
    assert sow.sow_opex_value == Decimal("300000.00")
    assert sow.sow_capex_value == Decimal("180000.00")
    assert sow.currency == "USD"


def test_descricao_vem_do_texto_apos_o_titulo(sow_docx: Path) -> None:
    """Description e obrigatorio na tela e nao tem rotulo proprio no documento."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.description is not None
    assert "Requirements gathering" in sow.description
    assert "ERP integration" in sow.description
    # A secao seguinte nao pode vazar para dentro da descricao.
    assert "120,000.00" not in sow.description


def test_rotulo_desconhecido_vira_extra(sow_docx: Path) -> None:
    """O que o nucleo nao previu nao se perde, e o mapa decide se usa."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.extras["sla_de_atendimento"] == "8 horas"


def test_form_values_usa_o_formato_de_data_da_configuracao(sow_docx: Path) -> None:
    """O ServiceNow publica o formato do usuario, e a tela so aceita aquele."""
    sow = extract_sow(read_docx(sow_docx))

    assert sow.form_values()["start_date"] == "2026-10-01"
    assert sow.form_values(date_format="%d/%m/%Y")["start_date"] == "01/10/2026"


def test_valor_vai_sem_separador_de_milhar(sow_docx: Path) -> None:
    """O campo de valor da tela nao aceita separador de milhar."""
    valores = extract_sow(read_docx(sow_docx)).form_values()

    assert valores["sow_total_value"] == "480000.00"


def test_divisao_por_tipo_precisa_fechar_com_o_total(tmp_path: Path) -> None:
    """A tela avisa: ou divide por tipo, ou informa o total. Somar errado e erro."""
    from docx import Document
    from pydantic import ValidationError

    documento = Document()
    documento.add_paragraph("SOW Name: Servico")
    documento.add_paragraph("SOW Opex Value: 100.00")
    documento.add_paragraph("SOW Capex Value: 100.00")
    documento.add_paragraph("SOW Total Value: 500.00")
    caminho = tmp_path / "somas.docx"
    documento.save(str(caminho))

    with pytest.raises(ValidationError, match="divisao por tipo soma"):
        extract_sow(read_docx(caminho))


def test_padroes_entram_quando_o_documento_cala(tmp_path: Path) -> None:
    """Responsavel e moeda podem vir da configuracao."""
    from docx import Document

    documento = Document()
    documento.add_paragraph("SOW Name: Servico avulso")
    documento.add_paragraph("Vendor: ACME")
    caminho = tmp_path / "curto.docx"
    documento.save(str(caminho))

    sow = extract_sow(
        read_docx(caminho), default_owner="compras@empresa.com", default_currency="BRL"
    )

    assert sow.sow_owner == "compras@empresa.com"
    assert sow.currency == "BRL"


def test_documento_sem_nome_falha(tmp_path: Path) -> None:
    """SOW Name e o primeiro obrigatorio da tela."""
    from docx import Document

    documento = Document()
    documento.add_paragraph("um texto corrido qualquer, sem rotulo nenhum, apenas prosa.")
    caminho = tmp_path / "sem-nome.docx"
    documento.save(str(caminho))

    with pytest.raises(ExtractionError, match="SOW Name"):
        extract_sow(read_docx(caminho))


def test_vigencia_invertida_e_barrada(tmp_path: Path) -> None:
    """Fim antes do inicio quase sempre e erro de leitura, nao intencao."""
    from docx import Document
    from pydantic import ValidationError

    documento = Document()
    documento.add_paragraph("SOW Name: Servico")
    documento.add_paragraph("Start Date: 2026-10-01")
    documento.add_paragraph("End Date: 2026-09-01")
    caminho = tmp_path / "invertido.docx"
    documento.save(str(caminho))

    with pytest.raises(ValidationError, match="vigencia invertida"):
        extract_sow(read_docx(caminho))
