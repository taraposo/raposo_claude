"""Testes da orquestracao."""

from __future__ import annotations

import json
from pathlib import Path

from ariba_po.config import Settings
from ariba_po.connectors.dry_run import DryRunConnector
from ariba_po.ingest.heuristic_extractor import HeuristicExtractor
from ariba_po.pipeline import collect_documents, process_document


def test_documento_valido_e_enviado(
    sample_document: Path, settings: Settings, tmp_path: Path
) -> None:
    """O fluxo completo grava o payload e devolve um identificador."""
    connector = DryRunConnector(settings, output_dir=tmp_path / "out")
    outcome = process_document(
        sample_document,
        extractor=HeuristicExtractor(settings),
        connector=connector,
        settings=settings,
        force=True,
    )

    assert outcome.error is None
    assert outcome.submitted
    assert outcome.result is not None
    assert outcome.result.requisition_id is not None

    gravados = list((tmp_path / "out").glob("*.json"))
    assert len(gravados) == 1
    payload = json.loads(gravados[0].read_text(encoding="utf-8"))
    assert len(payload["lineItems"]) == 3


def test_confianca_baixa_segura_a_submissao(
    sample_document: Path, settings: Settings, tmp_path: Path
) -> None:
    """O extrator heuristico entrega confianca 0.6, abaixo do minimo de 0.75."""
    connector = DryRunConnector(settings, output_dir=tmp_path / "out")
    outcome = process_document(
        sample_document,
        extractor=HeuristicExtractor(settings),
        connector=connector,
        settings=settings,
    )

    assert not outcome.submitted
    assert outcome.skipped_reason is not None
    assert "confianca" in outcome.skipped_reason


def test_erro_de_validacao_nao_envia(tmp_path: Path, settings: Settings) -> None:
    """Documento sem centro de custo para na validacao."""
    settings.default_cost_center = None
    document = tmp_path / "sem-centro.txt"
    document.write_text(
        "Fornecedor: ACME\nSolicitante: a@b.com\nItem 1 | 2 | EA | 100,00 | BRL\n",
        encoding="utf-8",
    )

    outcome = process_document(
        document,
        extractor=HeuristicExtractor(settings),
        connector=DryRunConnector(settings, output_dir=tmp_path / "out"),
        settings=settings,
        force=True,
    )

    assert not outcome.submitted
    assert outcome.skipped_reason is not None
    assert "centro de custo" in outcome.skipped_reason


def test_arquivo_invalido_nao_derruba_o_lote(tmp_path: Path, settings: Settings) -> None:
    """Um erro em um documento vira mensagem, nao excecao."""
    outcome = process_document(
        tmp_path / "nao-existe.pdf",
        extractor=HeuristicExtractor(settings),
        settings=settings,
        submit=False,
    )

    assert outcome.error is not None
    assert "nao encontrado" in outcome.error


def test_coleta_documentos_de_uma_pasta(tmp_path: Path) -> None:
    """Pastas sao expandidas apenas nos formatos suportados."""
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    (tmp_path / "b.docx").write_bytes(b"x")
    (tmp_path / "c.png").write_bytes(b"x")

    encontrados = [p.name for p in collect_documents([tmp_path])]
    assert encontrados == ["a.txt", "b.docx"]
