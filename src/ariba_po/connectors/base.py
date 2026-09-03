"""Contrato unico entre a logica de negocio e o Ariba.

Toda a regra de compras trabalha contra esta interface. Trocar API por automacao
de tela, ou o contrario, nao toca em extracao, validacao nem no CLI.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ariba_po.models import PurchaseOrder, Requisition, SubmissionResult


@runtime_checkable
class ProcurementConnector(Protocol):
    """Operacoes minimas que qualquer caminho de integracao precisa oferecer."""

    name: str

    def submit(self, requisition: Requisition) -> SubmissionResult:
        """Cria a requisicao no Ariba e devolve o identificador gerado."""
        ...

    def get_status(self, requisition_id: str) -> SubmissionResult:
        """Consulta o estado atual da requisicao."""
        ...

    def get_purchase_order(self, requisition_id: str) -> PurchaseOrder | None:
        """Devolve o PO emitido, quando a aprovacao ja terminou."""
        ...
