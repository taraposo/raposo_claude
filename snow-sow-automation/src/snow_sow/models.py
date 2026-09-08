"""Modelo de dominio do SOW.

O conjunto de campos de um SOW muda de instancia para instancia, entao o modelo
tem duas partes: um nucleo tipado, que as regras de negocio conhecem e validam, e
um dicionario extras para tudo que o documento traz mas o nucleo nao previu.

O elo entre o Word e o ServiceNow e o nome canonico do campo. O documento e lido
para nomes canonicos, e o mapa de campos leva nomes canonicos ate os seletores da
tela. Nenhum lado conhece o outro.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Deliverable(BaseModel):
    """Entrega prevista no SOW."""

    model_config = ConfigDict(str_strip_whitespace=True)

    description: str
    due_date: date | None = None
    amount: Decimal | None = None

    @property
    def as_line(self) -> str:
        """Representacao em uma linha, para campos de texto longo do formulario.

        A lista de entregas e lida por pessoas dentro de uma area de texto, entao
        o valor sai no formato brasileiro. Ja o valor total do SOW vai para um
        campo de numero e sai sem separador, em _to_text.
        """
        parts = [self.description]
        if self.due_date:
            parts.append(self.due_date.strftime("%d/%m/%Y"))
        if self.amount is not None:
            parts.append(format_brl(self.amount))
        return " | ".join(parts)


class SourceDocument(BaseModel):
    """Rastreabilidade do arquivo que originou o SOW."""

    path: str
    sha256: str
    paragraph_count: int = 0
    table_count: int = 0


class StatementOfWork(BaseModel):
    """SOW pronto para virar registro no ServiceNow."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str
    requester_email: str | None = None
    vendor_name: str | None = None
    project_name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    total_value: Decimal | None = None
    currency: str = "BRL"
    cost_center: str | None = None
    contract_reference: str | None = None
    scope: str | None = None
    deliverables: list[Deliverable] = Field(default_factory=list)

    extras: dict[str, str] = Field(default_factory=dict)
    source: SourceDocument | None = None
    notes: list[str] = Field(default_factory=list)

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, value: str) -> str:
        """Normaliza a moeda para maiusculas."""
        return value.upper()

    @model_validator(mode="after")
    def dates_in_order(self) -> StatementOfWork:
        """Uma vigencia que termina antes de comecar quase sempre e erro de leitura."""
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError(
                f"vigencia invertida: inicio {self.start_date} depois do fim {self.end_date}"
            )
        return self

    def form_values(self) -> dict[str, str]:
        """Achata o SOW em nome canonico para texto, como o formulario espera.

        Campos vazios ficam de fora, para que a checagem de obrigatorios enxergue
        ausencia de valor em vez de string vazia.
        """
        values: dict[str, str] = {}

        def put(name: str, value: object) -> None:
            if value is None:
                return
            text = _to_text(value)
            if text:
                values[name] = text

        put("title", self.title)
        put("requester_email", self.requester_email)
        put("vendor_name", self.vendor_name)
        put("project_name", self.project_name)
        put("start_date", self.start_date)
        put("end_date", self.end_date)
        put("total_value", self.total_value)
        put("currency", self.currency)
        put("cost_center", self.cost_center)
        put("contract_reference", self.contract_reference)
        put("scope", self.scope)

        if self.deliverables:
            put("deliverables", "\n".join(item.as_line for item in self.deliverables))

        for name, raw in self.extras.items():
            put(name, raw)

        return values


def format_brl(amount: Decimal) -> str:
    """Formata no padrao brasileiro: ponto no milhar, virgula no decimal."""
    americano = f"{amount:,.2f}"
    return americano.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _to_text(value: object) -> str:
    """Converte valores do dominio para o texto que sera digitado na tela."""
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return str(value).strip()
