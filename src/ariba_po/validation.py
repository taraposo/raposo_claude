"""Regras de negocio aplicadas antes de enviar a requisicao ao Ariba.

O objetivo e barrar no nosso lado o que o Ariba rejeitaria depois, e separar o que
pode seguir sozinho do que precisa de olho humano.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from ariba_po.config import Settings, get_settings
from ariba_po.models import Requisition


class Severity(StrEnum):
    """Gravidade de um achado da validacao."""

    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class Issue:
    """Um problema encontrado na requisicao."""

    severity: Severity
    field: str
    message: str


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Resultado consolidado da validacao."""

    issues: tuple[Issue, ...]

    @property
    def errors(self) -> tuple[Issue, ...]:
        """Achados que impedem a submissao."""
        return tuple(i for i in self.issues if i.severity is Severity.ERROR)

    @property
    def warnings(self) -> tuple[Issue, ...]:
        """Achados que pedem conferencia mas nao bloqueiam."""
        return tuple(i for i in self.issues if i.severity is Severity.WARNING)

    @property
    def ok(self) -> bool:
        """Indica se a requisicao pode ser submetida."""
        return not self.errors


def validate(requisition: Requisition, settings: Settings | None = None) -> ValidationReport:
    """Avalia a requisicao contra as regras de compras."""
    config = settings or get_settings()
    issues: list[Issue] = []

    if requisition.total <= Decimal("0"):
        issues.append(
            Issue(Severity.ERROR, "total", "o valor total da requisicao precisa ser maior que zero")
        )

    for index, item in enumerate(requisition.line_items, start=1):
        if item.unit_price == Decimal("0"):
            issues.append(
                Issue(
                    Severity.WARNING,
                    f"line_items[{index}].unit_price",
                    f"item '{item.description}' esta com preco unitario zerado",
                )
            )
        if len(item.description) < 3:
            issues.append(
                Issue(
                    Severity.ERROR,
                    f"line_items[{index}].description",
                    "descricao curta demais para ser aceita pelo Ariba",
                )
            )

    if not requisition.accounting.cost_center:
        issues.append(
            Issue(
                Severity.ERROR,
                "accounting.cost_center",
                "centro de custo ausente. Informe no documento ou em ARIBA_DEFAULT_COST_CENTER",
            )
        )

    if not requisition.supplier.ariba_supplier_id:
        issues.append(
            Issue(
                Severity.WARNING,
                "supplier.ariba_supplier_id",
                "fornecedor sem ID do Ariba. A busca sera feita pelo nome, o que pode falhar",
            )
        )

    confidence = requisition.extraction_confidence
    if confidence is not None and confidence < config.approval_threshold:
        issues.append(
            Issue(
                Severity.WARNING,
                "extraction_confidence",
                f"confianca da extracao {confidence:.2f} abaixo do minimo "
                f"{config.approval_threshold:.2f}. Revise antes de submeter",
            )
        )

    for note in requisition.extraction_notes:
        issues.append(Issue(Severity.WARNING, "extraction_notes", note))

    return ValidationReport(issues=tuple(issues))
