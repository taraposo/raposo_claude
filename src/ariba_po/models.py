"""Modelo de dominio.

O fluxo do Ariba Buying nao cria uma ordem de compra diretamente. O usuario cria
uma requisicao (PR), ela percorre a cadeia de aprovacao e o Ariba emite o PO.
Por isso a entidade central aqui e a requisicao, e o PO aparece como resultado.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RequisitionStatus(StrEnum):
    """Estados possiveis de uma requisicao no Ariba."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVING = "approving"
    APPROVED = "approved"
    ORDERED = "ordered"
    DENIED = "denied"
    FAILED = "failed"


class Supplier(BaseModel):
    """Fornecedor sugerido no documento de origem."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str
    ariba_supplier_id: str | None = None
    tax_id: str | None = Field(default=None, description="CNPJ ou CPF sem formatacao")
    contact_email: str | None = None

    @field_validator("tax_id")
    @classmethod
    def strip_tax_id(cls, value: str | None) -> str | None:
        """Mantem apenas digitos no CNPJ ou CPF."""
        if value is None:
            return None
        digits = "".join(c for c in value if c.isdigit())
        return digits or None


class LineItem(BaseModel):
    """Item de linha da requisicao."""

    model_config = ConfigDict(str_strip_whitespace=True)

    description: str
    quantity: Decimal = Field(gt=0)
    unit_of_measure: str = Field(default="EA", description="Unidade no padrao UN/CEFACT")
    unit_price: Decimal = Field(ge=0)
    currency: str = Field(default="BRL", min_length=3, max_length=3)
    commodity_code: str | None = Field(default=None, description="Codigo UNSPSC")
    supplier_part_number: str | None = None
    need_by: date | None = None

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, value: str) -> str:
        """Normaliza a moeda para maiusculas."""
        return value.upper()

    @property
    def total(self) -> Decimal:
        """Valor total da linha."""
        return self.quantity * self.unit_price


class Accounting(BaseModel):
    """Contabilizacao aplicada a requisicao inteira."""

    model_config = ConfigDict(str_strip_whitespace=True)

    cost_center: str | None = None
    company_code: str | None = None
    gl_account: str | None = None
    internal_order: str | None = None
    wbs_element: str | None = None


class SourceDocument(BaseModel):
    """Rastreabilidade do arquivo que originou a requisicao."""

    path: str
    media_type: str
    sha256: str
    page_count: int | None = None


class Requisition(BaseModel):
    """Requisicao pronta para ser enviada ao Ariba."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str
    requester_email: str
    supplier: Supplier
    line_items: list[LineItem] = Field(min_length=1)
    accounting: Accounting = Field(default_factory=Accounting)
    justification: str | None = None
    external_reference: str | None = Field(
        default=None, description="Numero do documento de origem, contrato ou proposta"
    )
    source: SourceDocument | None = None
    extraction_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extraction_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def single_currency(self) -> Requisition:
        """O Ariba nao aceita moedas diferentes na mesma requisicao."""
        currencies = {item.currency for item in self.line_items}
        if len(currencies) > 1:
            raise ValueError(f"requisicao com moedas diferentes: {sorted(currencies)}")
        return self

    @property
    def currency(self) -> str:
        """Moeda da requisicao."""
        return self.line_items[0].currency

    @property
    def total(self) -> Decimal:
        """Soma dos itens de linha."""
        return sum((item.total for item in self.line_items), Decimal("0"))


class PurchaseOrder(BaseModel):
    """Ordem de compra emitida pelo Ariba apos a aprovacao."""

    order_number: str
    requisition_id: str
    status: str
    total: Decimal | None = None
    currency: str | None = None
    supplier_name: str | None = None


class SubmissionResult(BaseModel):
    """Retorno de uma submissao ao Ariba."""

    requisition_id: str | None
    status: RequisitionStatus
    connector: str
    purchase_order: PurchaseOrder | None = None
    message: str | None = None
    raw: dict[str, object] = Field(default_factory=dict)
