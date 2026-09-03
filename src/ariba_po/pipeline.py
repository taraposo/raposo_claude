"""Orquestracao: documento, requisicao, validacao e submissao.

Uma regra guia esta camada: nada e enviado ao Ariba sem passar pela validacao, e
qualquer requisicao com confianca baixa espera revisao humana, a menos que o
operador assuma a responsabilidade com force.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ariba_po.config import Settings, get_settings
from ariba_po.connectors.base import ProcurementConnector
from ariba_po.errors import AribaPOError
from ariba_po.ingest.base import Extractor
from ariba_po.ingest.loaders import load_document
from ariba_po.models import Requisition, SubmissionResult
from ariba_po.validation import ValidationReport, validate


@dataclass(slots=True)
class ProcessOutcome:
    """Resultado do processamento de um documento."""

    path: Path
    requisition: Requisition | None = None
    report: ValidationReport | None = None
    result: SubmissionResult | None = None
    skipped_reason: str | None = None
    error: str | None = None

    @property
    def submitted(self) -> bool:
        """Indica se a requisicao chegou ao Ariba."""
        return self.result is not None

    @property
    def status_label(self) -> str:
        """Rotulo curto para exibir em tabela."""
        if self.error:
            return "erro"
        if self.result:
            return f"enviado ({self.result.status})"
        if self.skipped_reason:
            return "revisar"
        return "processado"


def process_document(
    path: str | Path,
    *,
    extractor: Extractor,
    connector: ProcurementConnector | None = None,
    settings: Settings | None = None,
    submit: bool = True,
    force: bool = False,
) -> ProcessOutcome:
    """Le um documento e, quando ele passa na validacao, envia ao Ariba."""
    config = settings or get_settings()
    outcome = ProcessOutcome(path=Path(path))

    try:
        document = load_document(path)
        requisition = extractor.extract(document)
        outcome.requisition = requisition

        report = validate(requisition, config)
        outcome.report = report

        if not report.ok:
            outcome.skipped_reason = "; ".join(issue.message for issue in report.errors)
            return outcome

        if not submit or connector is None:
            return outcome

        confidence = requisition.extraction_confidence
        below_threshold = confidence is not None and confidence < config.approval_threshold
        if below_threshold and not force:
            outcome.skipped_reason = (
                f"confianca {confidence:.2f} abaixo de {config.approval_threshold:.2f}. "
                "Revise e reenvie com force quando estiver correto"
            )
            return outcome

        outcome.result = connector.submit(requisition)
        return outcome

    except AribaPOError as exc:
        outcome.error = str(exc)
        return outcome
    except Exception as exc:  # pragma: no cover - falha inesperada nao pode parar o lote
        outcome.error = f"{type(exc).__name__}: {exc}"
        return outcome


def process_batch(
    paths: Iterable[str | Path],
    *,
    extractor: Extractor,
    connector: ProcurementConnector | None = None,
    settings: Settings | None = None,
    submit: bool = True,
    force: bool = False,
) -> list[ProcessOutcome]:
    """Processa varios documentos sem deixar que um erro derrube o lote."""
    return [
        process_document(
            path,
            extractor=extractor,
            connector=connector,
            settings=settings,
            submit=submit,
            force=force,
        )
        for path in paths
    ]


def collect_documents(inputs: Sequence[str | Path]) -> list[Path]:
    """Expande diretorios em arquivos suportados, em ordem estavel."""
    from ariba_po.ingest.loaders import SUPPORTED_SUFFIXES

    found: list[Path] = []
    for entry in inputs:
        path = Path(entry).expanduser()
        if path.is_dir():
            found.extend(
                sorted(p for p in path.rglob("*") if p.suffix.lower() in SUPPORTED_SUFFIXES)
            )
        else:
            found.append(path)
    return found
