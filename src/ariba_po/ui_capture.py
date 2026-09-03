"""Transforma a captura da tela em um mapa de seletores.

O arquivo de entrada vem de tools/capturar-seletores.js, colado no console do
navegador. Aqui cada papel esperado pelo conector de UI e casado com o elemento
mais provavel, por rotulo, aria-label, placeholder, nome e texto do botao.

O casamento e uma sugestao, nao uma certeza. O que nao casar sai na lista de
pendencias, para ser preenchido a mao a partir da propria captura.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from pydantic import BaseModel

ACTION_TAGS = ("button", "a")
FIELD_TAGS = ("input", "textarea", "select")


class CapturedElement(BaseModel):
    """Um elemento visivel encontrado na tela."""

    tag: str
    type: str | None = None
    id: str | None = None
    name: str | None = None
    label: str | None = None
    aria_label: str | None = None
    placeholder: str | None = None
    text: str | None = None
    selector: str
    visible: bool = True

    @property
    def haystack(self) -> str:
        """Todo o texto associado ao elemento, normalizado para comparacao."""
        parts = [self.label, self.aria_label, self.placeholder, self.name, self.id, self.text]
        return _normalize(" ".join(part for part in parts if part))


class Capture(BaseModel):
    """Conteudo do arquivo captura-ariba.json."""

    url: str | None = None
    captured_at: str | None = None
    elements: list[CapturedElement]


@dataclass(frozen=True, slots=True)
class Rule:
    """Como reconhecer um papel na tela."""

    keywords: tuple[str, ...]
    tags: tuple[str, ...]
    input_types: tuple[str, ...] = ()


# Rotulos em portugues e em ingles, ja que o locale da tela varia por usuario.
RULES: dict[str, Rule] = {
    "login_user": Rule(("usuario", "user name", "username", "email", "login"), FIELD_TAGS),
    "login_password": Rule(("senha", "password"), FIELD_TAGS, ("password",)),
    "login_submit": Rule(("entrar", "acessar", "sign in", "log in", "login"), ACTION_TAGS),
    "create_requisition": Rule(
        (
            "criar requisicao",
            "nova requisicao",
            "criar solicitacao",
            "create request",
            "new request",
        ),
        ACTION_TAGS,
    ),
    "supplier": Rule(("fornecedor", "supplier", "vendor"), FIELD_TAGS),
    "cost_center": Rule(("centro de custo", "cost center", "costcenter"), FIELD_TAGS),
    "item_description": Rule(("descricao", "description", "nome do item"), FIELD_TAGS),
    "item_quantity": Rule(("quantidade", "quantity", "qtd", "qty"), FIELD_TAGS),
    "item_price": Rule(("preco", "price", "valor unitario", "unit price"), FIELD_TAGS),
    "add_item": Rule(("adicionar", "incluir item", "add item", "add to cart"), ACTION_TAGS),
    "submit_requisition": Rule(
        ("enviar", "submeter", "submit", "finalizar", "checkout"), ACTION_TAGS
    ),
    "requisition_id": Rule(
        ("numero da requisicao", "requisition id", "request id", "pr number"), ()
    ),
}


@dataclass(slots=True)
class SelectorDraft:
    """Resultado do casamento entre captura e papeis."""

    mapping: dict[str, str] = field(default_factory=dict)
    unmatched: list[str] = field(default_factory=list)
    matched_by: dict[str, str] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        """Indica se todos os papeis foram encontrados."""
        return not self.unmatched


def build_selector_map(capture: Capture) -> SelectorDraft:
    """Casa cada papel com o elemento mais provavel da captura."""
    draft = SelectorDraft()

    for role, rule in RULES.items():
        best = _best_match(capture.elements, rule)
        if best is None:
            draft.unmatched.append(role)
            continue
        element, evidence = best
        draft.mapping[role] = element.selector
        draft.matched_by[role] = evidence

    return draft


def _best_match(elements: list[CapturedElement], rule: Rule) -> tuple[CapturedElement, str] | None:
    """Escolhe o elemento com a evidencia textual mais especifica."""
    candidates: list[tuple[int, CapturedElement, str]] = []

    for element in elements:
        if rule.tags and element.tag not in rule.tags:
            continue
        if rule.input_types and (element.type or "") not in rule.input_types:
            continue

        haystack = element.haystack
        for keyword in rule.keywords:
            if _normalize(keyword) in haystack:
                # Palavra-chave mais longa vence, por ser menos ambigua.
                candidates.append((len(keyword), element, keyword))
                break

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    _, element, keyword = candidates[0]
    return element, keyword


def _normalize(text: str) -> str:
    """Remove acentos e reduz a caixa para comparar rotulos."""
    stripped = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(c for c in stripped if not unicodedata.combining(c))
