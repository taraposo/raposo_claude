"""Esquema plano usado na extracao.

Os tipos aqui sao simples de proposito. Modelos de linguagem e formularios livres
produzem numeros e datas como texto, entao a conversao para Decimal e date fica
concentrada em um lugar so, na fronteira com o dominio.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field

from ariba_po.errors import ExtractionError
from ariba_po.models import Accounting, LineItem, Requisition, Supplier


class DraftLineItem(BaseModel):
    """Item de linha como aparece no documento."""

    description: str = Field(description="Descricao do produto ou servico")
    quantity: float = Field(description="Quantidade solicitada")
    unit_of_measure: str = Field(default="EA", description="Unidade, por exemplo EA, HUR, KGM")
    unit_price: float = Field(description="Preco unitario sem impostos")
    currency: str = Field(default="BRL", description="Codigo ISO da moeda, por exemplo BRL ou USD")
    commodity_code: str | None = Field(default=None, description="Codigo UNSPSC quando informado")
    supplier_part_number: str | None = Field(
        default=None, description="Codigo do item no fornecedor"
    )
    need_by: str | None = Field(
        default=None, description="Data de necessidade no formato AAAA-MM-DD"
    )


class DraftSupplier(BaseModel):
    """Fornecedor como aparece no documento."""

    name: str = Field(description="Razao social ou nome fantasia do fornecedor")
    ariba_supplier_id: str | None = Field(default=None, description="ID do fornecedor no Ariba")
    tax_id: str | None = Field(default=None, description="CNPJ ou CPF")
    contact_email: str | None = Field(default=None, description="Email de contato")


class DraftRequisition(BaseModel):
    """Requisicao extraida antes da normalizacao."""

    title: str = Field(description="Titulo curto que resume a compra")
    requester_email: str | None = Field(default=None, description="Email do solicitante")
    supplier: DraftSupplier
    line_items: list[DraftLineItem] = Field(description="Itens solicitados, um por linha")
    cost_center: str | None = Field(default=None, description="Centro de custo")
    company_code: str | None = Field(default=None, description="Codigo da empresa")
    gl_account: str | None = Field(default=None, description="Conta contabil")
    internal_order: str | None = Field(default=None, description="Ordem interna")
    wbs_element: str | None = Field(default=None, description="Elemento PEP")
    justification: str | None = Field(default=None, description="Justificativa da compra")
    external_reference: str | None = Field(
        default=None, description="Numero da proposta, contrato ou documento de origem"
    )
    confidence: float = Field(
        default=0.0,
        description="Confianca de 0 a 1 na leitura do documento como um todo",
    )
    notes: list[str] = Field(
        default_factory=list,
        description="Campos ambiguos, ausentes ou que exigem conferencia humana",
    )

    def to_domain(
        self,
        *,
        default_requester: str | None = None,
        default_cost_center: str | None = None,
        default_company_code: str | None = None,
    ) -> Requisition:
        """Converte o rascunho em uma requisicao validada."""
        requester = self.requester_email or default_requester
        if not requester:
            raise ExtractionError(
                "solicitante nao encontrado no documento e "
                "ARIBA_DEFAULT_REQUESTER nao esta definido"
            )

        if not self.line_items:
            raise ExtractionError("nenhum item de linha foi encontrado no documento")

        return Requisition(
            title=self.title,
            requester_email=requester,
            supplier=Supplier(**self.supplier.model_dump()),
            line_items=[_line_to_domain(item) for item in self.line_items],
            accounting=Accounting(
                cost_center=self.cost_center or default_cost_center,
                company_code=self.company_code or default_company_code,
                gl_account=self.gl_account,
                internal_order=self.internal_order,
                wbs_element=self.wbs_element,
            ),
            justification=self.justification,
            external_reference=self.external_reference,
            extraction_confidence=max(0.0, min(1.0, self.confidence)),
            extraction_notes=list(self.notes),
        )


def _line_to_domain(item: DraftLineItem) -> LineItem:
    """Converte numeros e datas do rascunho para os tipos do dominio."""
    try:
        quantity = Decimal(str(item.quantity))
        unit_price = Decimal(str(item.unit_price))
    except (InvalidOperation, ValueError) as exc:
        raise ExtractionError(
            f"valor numerico invalido no item '{item.description}': {exc}"
        ) from exc

    need_by: date | None = None
    if item.need_by:
        try:
            need_by = date.fromisoformat(item.need_by.strip())
        except ValueError as exc:
            raise ExtractionError(
                f"data de necessidade invalida no item '{item.description}': {item.need_by}"
            ) from exc

    return LineItem(
        description=item.description,
        quantity=quantity,
        unit_of_measure=item.unit_of_measure or "EA",
        unit_price=unit_price,
        currency=item.currency or "BRL",
        commodity_code=item.commodity_code,
        supplier_part_number=item.supplier_part_number,
        need_by=need_by,
    )
