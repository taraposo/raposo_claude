"""Conector local, sem chamada externa.

Grava o payload que seria enviado ao Ariba em out/ e devolve um resultado simulado.
E o conector usado nos testes e enquanto a liberacao de API nao sai.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from ariba_po.config import Settings, get_settings
from ariba_po.models import PurchaseOrder, Requisition, RequisitionStatus, SubmissionResult
from ariba_po.payloads import build_requisition_payload


class DryRunConnector:
    """Simula a submissao gravando o payload em disco."""

    name = "dry_run"

    def __init__(self, settings: Settings | None = None, output_dir: Path | None = None) -> None:
        """Define onde os payloads simulados serao gravados."""
        self.settings = settings or get_settings()
        self.output_dir = output_dir or Path("out")

    def submit(self, requisition: Requisition) -> SubmissionResult:
        """Grava o payload e devolve um identificador ficticio."""
        payload = build_requisition_payload(requisition, self.settings)
        requisition_id = f"DRY-{uuid.uuid4().hex[:10].upper()}"

        self.output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        target = self.output_dir / f"{stamp}-{requisition_id}.json"
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        return SubmissionResult(
            requisition_id=requisition_id,
            status=RequisitionStatus.DRAFT,
            connector=self.name,
            message=f"payload gravado em {target}",
            raw=payload,
        )

    def get_status(self, requisition_id: str) -> SubmissionResult:
        """Devolve sempre rascunho, ja que nada foi enviado."""
        return SubmissionResult(
            requisition_id=requisition_id,
            status=RequisitionStatus.DRAFT,
            connector=self.name,
            message="execucao simulada, nenhuma requisicao existe no Ariba",
        )

    def get_purchase_order(self, requisition_id: str) -> PurchaseOrder | None:
        """Nao existe PO em execucao simulada."""
        return None
