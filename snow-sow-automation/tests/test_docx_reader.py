"""Testes da leitura do documento Word."""

from __future__ import annotations

from pathlib import Path

import pytest

from snow_sow.errors import DocumentError
from snow_sow.ingest.docx_reader import normalize_label, read_docx


def test_le_paragrafos_e_tabelas_na_ordem(sow_docx: Path) -> None:
    """A ordem original importa, porque o escopo e o texto que segue o titulo."""
    conteudo = read_docx(sow_docx)

    assert len(conteudo.paragraphs) > 5
    assert len(conteudo.tables) == 1
    assert len(conteudo.sha256) == 64

    textos = [bloco.text for bloco in conteudo.paragraphs]
    assert textos.index("Description") < textos.index(
        "Requirements gathering with the procurement and tax teams."
    )


def test_extrai_pares_rotulo_valor(sow_docx: Path) -> None:
    """Linhas no formato 'Rotulo: valor' viram pares consultaveis."""
    pares = read_docx(sow_docx).pairs

    assert pares["vendor"] == "ACME Consulting"
    assert pares["sow name"] == "Implementation of the procurement portal"
    assert pares["sow total value"] == "480,000.00"


def test_tabela_de_dados_nao_vira_par_rotulo_valor(sow_docx: Path) -> None:
    """A tabela Cost Per Year tem cabecalho e linhas, nao rotulo e valor.

    Sem essa distincao o cabecalho viraria um campo chamado "year" com valor
    "Value", e cada ano viraria um campo com nome de ano.
    """
    pares = read_docx(sow_docx).pairs

    assert "year" not in pares
    assert "2026" not in pares


def test_tabela_de_rotulos_continua_virando_par(tmp_path: Path) -> None:
    """Tabela de duas colunas com nome de campo na esquerda ainda e lida."""
    from docx import Document

    documento = Document()
    tabela = documento.add_table(rows=0, cols=2)
    for rotulo, valor in (("Vendor", "ACME Consulting"), ("SOW Total Value", "480,000.00")):
        celulas = tabela.add_row().cells
        celulas[0].text = rotulo
        celulas[1].text = valor
    caminho = tmp_path / "tabela.docx"
    documento.save(str(caminho))

    pares = read_docx(caminho).pairs

    assert pares["vendor"] == "ACME Consulting"
    assert pares["sow total value"] == "480,000.00"


def test_titulo_de_secao_e_reconhecido(sow_docx: Path) -> None:
    """Estilo de titulo do Word marca a quebra entre secoes."""
    conteudo = read_docx(sow_docx)
    descricao = next(p for p in conteudo.paragraphs if p.text == "Description")

    assert descricao.looks_like_heading


def test_arquivo_doc_antigo_e_recusado(tmp_path: Path) -> None:
    """O formato .doc binario nao e lido, e o erro precisa dizer isso."""
    antigo = tmp_path / "sow.doc"
    antigo.write_bytes(b"qualquer coisa")

    with pytest.raises(DocumentError, match=r"\.docx"):
        read_docx(antigo)


def test_arquivo_ausente_falha_claro(tmp_path: Path) -> None:
    """Caminho errado e o erro mais comum de todos."""
    with pytest.raises(DocumentError, match="nao encontrado"):
        read_docx(tmp_path / "nao-existe.docx")


def test_normalizacao_de_rotulo_tira_acento_e_pontuacao() -> None:
    """Rotulos chegam com acento, caixa e pontuacao variadas."""
    assert normalize_label("  Centro de Custo:  ") == "centro de custo"
    assert normalize_label("Início") == "inicio"
