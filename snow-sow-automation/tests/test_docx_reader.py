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
    assert textos.index("Escopo") < textos.index(
        "Levantamento de requisitos junto as areas de compras e fiscal."
    )


def test_extrai_pares_rotulo_valor(sow_docx: Path) -> None:
    """Linhas no formato 'Rotulo: valor' viram pares consultaveis."""
    pares = read_docx(sow_docx).pairs

    assert pares["fornecedor"] == "ACME Consultoria"
    assert pares["centro de custo"] == "CC-1042"
    assert pares["valor total"] == "R$ 480.000,00"


def test_titulo_de_secao_e_reconhecido(sow_docx: Path) -> None:
    """Estilo de titulo do Word marca a quebra entre secoes."""
    conteudo = read_docx(sow_docx)
    escopo = next(p for p in conteudo.paragraphs if p.text == "Escopo")

    assert escopo.looks_like_heading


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
