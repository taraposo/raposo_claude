"""Mapa de campos: liga nomes canonicos aos seletores da tela do ServiceNow.

Este e o unico arquivo que conhece a tela. Trocar de instancia, de item de
catalogo ou de tabela e trocar o JSON, sem tocar em leitura de documento nem em
regra de negocio.
"""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from snow_sow.errors import FieldMapError


class Widget(StrEnum):
    """Tipos de campo que a automacao sabe preencher."""

    TEXT = "text"
    TEXTAREA = "textarea"
    SELECT = "select"
    REFERENCE = "reference"
    DATE = "date"
    CHECKBOX = "checkbox"


class Locator(BaseModel):
    """Como encontrar um elemento na pagina."""

    selector: str
    by: str = Field(default="css", pattern="^(css|xpath|id|name)$")


class FieldSpec(Locator):
    """Um campo do formulario, ligado a um nome canonico do dominio."""

    canonical: str
    widget: Widget = Widget.TEXT
    required: bool = False
    label: str | None = None
    option_selector: str | None = Field(
        default=None,
        description="Item da lista de sugestoes de um campo de referencia, quando existir",
    )
    activate: Locator | None = Field(
        default=None,
        description=(
            "Elemento a clicar antes de preencher. Serve para campo em aba: com "
            "formulario em abas o campo existe no DOM mas fica escondido, e "
            "digitar em elemento escondido falha"
        ),
    )


class FieldMap(BaseModel):
    """Conteudo do sow_fields.json."""

    form_url: str | None = None
    frame: str | None = Field(
        default="gsft_main",
        description="Iframe onde o formulario vive. Use null no Service Portal, que nao usa iframe",
    )
    fields: list[FieldSpec]
    save: Locator | None = Field(
        default=None, description="Botao que grava o registro sem disparar aprovacao"
    )
    submit_for_review: Locator | None = Field(
        default=None,
        description=(
            "Botao que envia para revisao. Dispara a cadeia de aprovacao, entao a "
            "automacao so o aciona quando o operador pede explicitamente"
        ),
    )
    record_number: Locator | None = None
    attachment_button: Locator | None = None
    attachment_input: Locator | None = None

    @property
    def by_canonical(self) -> dict[str, FieldSpec]:
        """Campos indexados pelo nome canonico."""
        return {field.canonical: field for field in self.fields}

    @property
    def required_names(self) -> list[str]:
        """Nomes canonicos marcados como obrigatorios na tela."""
        return [field.canonical for field in self.fields if field.required]

    def missing_required(self, values: dict[str, str]) -> list[str]:
        """Obrigatorios da tela que o documento nao forneceu.

        Roda antes de abrir o navegador, para que um documento incompleto falhe em
        um segundo e nao no meio do preenchimento.
        """
        return [name for name in self.required_names if not values.get(name)]

    def label_for(self, canonical: str) -> str:
        """Rotulo amigavel do campo, com o nome canonico como reserva."""
        spec = self.by_canonical.get(canonical)
        return spec.label if spec and spec.label else canonical


def load_field_map(path: Path) -> FieldMap:
    """Le e valida o mapa de campos."""
    if not path.is_file():
        raise FieldMapError(
            f"{path} nao encontrado. O projeto precisa do mapa de campos da sua "
            "instancia. Veja docs/mapear-campos.md"
        )

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise FieldMapError(f"{path} nao e um JSON valido: {exc}") from exc

    try:
        field_map = FieldMap.model_validate(raw)
    except ValidationError as exc:
        raise FieldMapError(f"mapa de campos invalido em {path}: {exc}") from exc

    if not field_map.fields:
        raise FieldMapError(f"{path} nao declara nenhum campo")

    duplicates = _duplicates([field.canonical for field in field_map.fields])
    if duplicates:
        raise FieldMapError(f"nomes canonicos repetidos em {path}: {', '.join(duplicates)}")

    return field_map


def _duplicates(names: list[str]) -> list[str]:
    """Nomes que aparecem mais de uma vez, preservando a ordem."""
    seen: set[str] = set()
    repeated: list[str] = []
    for name in names:
        if name in seen and name not in repeated:
            repeated.append(name)
        seen.add(name)
    return repeated
