"""Modelo de dominio do SOW.

Os nomes dos campos seguem os rotulos do formulario u_sow_contracts, normalizados:
"SOW Name" vira sow_name, "SOW Total Value" vira sow_total_value. Esse nome
canonico e o unico acordo entre o leitor do Word e o preenchedor da tela, e manter
a mesma grafia dos dois lados evita uma camada de traducao que so serviria para
esconder erro de digitacao.

Campos que o documento traz e o nucleo nao previu nao sao descartados: vao para
extras, e o mapa de campos decide se alguma coisa na tela os recebe.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_DATE_FORMAT = "%Y-%m-%d"


class SourceDocument(BaseModel):
    """Rastreabilidade do arquivo que originou o SOW."""

    path: str
    sha256: str
    paragraph_count: int = 0
    table_count: int = 0


class StatementOfWork(BaseModel):
    """SOW pronto para virar registro em u_sow_contracts."""

    model_config = ConfigDict(str_strip_whitespace=True)

    # Obrigatorios na tela, marcados com asterisco vermelho.
    sow_name: str
    vendor: str | None = None
    sow_type: str | None = None
    function: str | None = None
    sow_owner: str | None = None
    sow_total_value: Decimal | None = None
    budget: str | None = None
    commercial_approver: str | None = None
    contracting_approach: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = None

    # Opcionais da tela.
    currency: str = "USD"
    sow_opex_value: Decimal | None = None
    sow_capex_value: Decimal | None = None
    sow_transformation_value: Decimal | None = None
    comments_for_approver: str | None = None
    ppm_project_id: str | None = None
    portfolio: str | None = None
    vendor_sow_number: str | None = None
    po_number: str | None = None
    po_expiry_date: date | None = None
    parent_contract: str | None = None
    business_capability: str | None = None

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
        """Vigencia que termina antes de comecar quase sempre e erro de leitura."""
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError(
                f"vigencia invertida: inicio {self.start_date} depois do fim {self.end_date}"
            )
        return self

    @model_validator(mode="after")
    def split_matches_total(self) -> StatementOfWork:
        """A tela avisa: ou divide por tipo, ou informa o total.

        Quando o documento traz os dois, a soma precisa fechar, senao o registro
        nasce com numeros que se contradizem.
        """
        partes = [self.sow_opex_value, self.sow_capex_value, self.sow_transformation_value]
        informadas = [valor for valor in partes if valor is not None]
        if informadas and self.sow_total_value is not None:
            soma = sum(informadas, Decimal("0"))
            if soma != self.sow_total_value:
                raise ValueError(
                    f"a divisao por tipo soma {soma} e o total informado e {self.sow_total_value}"
                )
        return self

    def form_values(self, *, date_format: str = DEFAULT_DATE_FORMAT) -> dict[str, str]:
        """Achata o SOW em nome canonico para texto, como o formulario espera.

        O formato de data vem da configuracao porque e a preferencia do usuario no
        ServiceNow que manda, e ela aparece em g_user_date_format na propria pagina.
        Campos vazios ficam de fora, para que a checagem de obrigatorios enxergue
        ausencia de valor em vez de string vazia.
        """
        values: dict[str, str] = {}

        def put(name: str, value: object) -> None:
            if value is None:
                return
            texto = _to_text(value, date_format)
            if texto:
                values[name] = texto

        for name in (
            "sow_name",
            "vendor",
            "sow_type",
            "function",
            "sow_owner",
            "sow_total_value",
            "budget",
            "commercial_approver",
            "contracting_approach",
            "start_date",
            "end_date",
            "description",
            "currency",
            "sow_opex_value",
            "sow_capex_value",
            "sow_transformation_value",
            "comments_for_approver",
            "ppm_project_id",
            "portfolio",
            "vendor_sow_number",
            "po_number",
            "po_expiry_date",
            "parent_contract",
            "business_capability",
        ):
            put(name, getattr(self, name))

        for name, raw in self.extras.items():
            put(name, raw)

        return values


def _to_text(value: object, date_format: str) -> str:
    """Converte valores do dominio para o texto que sera digitado na tela."""
    if isinstance(value, date):
        return value.strftime(date_format)
    if isinstance(value, Decimal):
        # A instancia usa ponto como separador decimal e nenhum separador de
        # milhar no campo de valor, entao o numero vai cru.
        return f"{value:.2f}"
    return str(value).strip()
