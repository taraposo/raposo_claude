"""Rascunho do mapa de campos a partir de uma captura da tela.

O arquivo de entrada vem de tools/capturar-campos-snow.js, colado no console do
navegador. O casamento usa os mesmos rotulos que o leitor do Word conhece, para
que os dois lados falem o mesmo nome canonico sem ninguem traduzir no meio.
"""

from __future__ import annotations

from typing import Any

from snow_sow.errors import FieldMapError
from snow_sow.ingest.docx_reader import normalize_label
from snow_sow.ingest.extractor import LABELS

# Campos que existem na tela mas nao chegam como rotulo no documento.
FORM_ONLY_LABELS: dict[str, tuple[str, ...]] = {
    "description": ("description", "descricao", "escopo", "scope"),
    "number": ("number", "numero"),
}

ALL_LABELS = {**LABELS, **FORM_ONLY_LABELS}

DATE_HINTS = ("data", "date", "inicio", "termino", "vigencia", "prazo")


def build_field_map_draft(capture: dict[str, Any]) -> dict[str, Any]:
    """Converte a captura em um mapa de campos pronto para revisao."""
    elementos = capture.get("elements")
    if not isinstance(elementos, list) or not elementos:
        raise FieldMapError("a captura nao traz nenhum elemento")

    abas = [str(nome) for nome in capture.get("tabs") or []]
    campos: list[dict[str, Any]] = []
    usados: set[str] = set()

    for elemento in elementos:
        seletor = elemento.get("selector")
        if not seletor:
            continue

        canonico = _guess_canonical(elemento)
        if not canonico or canonico in usados:
            continue

        usados.add(canonico)
        campo: dict[str, Any] = {
            "canonical": canonico,
            "selector": seletor,
            "by": "css",
            "widget": _guess_widget(elemento),
            "label": elemento.get("label") or elemento.get("aria_label") or None,
        }
        if elemento.get("required"):
            campo["required"] = True
        ativacao = _activate_for(elemento, abas)
        if ativacao:
            campo["activate"] = ativacao
        campos.append(campo)

    if not campos:
        raise FieldMapError(
            "nenhum campo reconhecido. Abra a captura e preencha o mapa a mao, "
            "usando os nomes canonicos que 'snow-sow ler' mostra"
        )

    return {
        "form_url": capture.get("url"),
        "frame": capture.get("frame", "gsft_main"),
        "fields": campos,
        "save": _find_action(elementos, ("save", "submit", "salvar", "update")),
        "submit_for_review": _find_action(elementos, ("submit for review", "enviar para revisao")),
        "record_number": None,
        "attachment_input": _find_attachment(elementos),
    }


def _activate_for(elemento: dict[str, Any], abas: list[str]) -> dict[str, str] | None:
    """Aba que precisa ser aberta antes de preencher um campo escondido.

    Com formulario em abas o campo existe no DOM e mesmo assim recusa texto, e a
    captura marca esse campo com visible false e com o indice da secao onde ele
    mora. A aba de indice i mostra a secao de indice i, e e essa correspondencia
    que vira o clique.
    """
    if elemento.get("visible", True):
        return None

    indice = elemento.get("section_index")
    if not isinstance(indice, int) or not 0 <= indice < len(abas):
        return None

    legenda = abas[indice].strip()
    if not legenda:
        return None

    # Aspas dentro do texto quebrariam o xpath, e legenda com os dois tipos nao
    # tem forma segura de escrever aqui.
    if "'" not in legenda:
        comparacao = f"'{legenda}'"
    elif '"' not in legenda:
        comparacao = f'"{legenda}"'
    else:
        return None

    return {
        "selector": (
            f"//span[contains(@class,'tab_caption_text') and normalize-space()={comparacao}]"
        ),
        "by": "xpath",
    }


def _guess_canonical(elemento: dict[str, Any]) -> str | None:
    """Casa o elemento com um nome canonico pelo texto associado a ele."""
    texto = normalize_label(
        " ".join(
            str(elemento.get(chave) or "")
            for chave in ("label", "aria_label", "placeholder", "name", "id")
        )
    )
    if not texto:
        return None

    melhor: tuple[int, str] | None = None
    for canonico, apelidos in ALL_LABELS.items():
        for apelido in apelidos:
            if apelido in texto and (melhor is None or len(apelido) > melhor[0]):
                melhor = (len(apelido), canonico)
    return melhor[1] if melhor else None


def _guess_widget(elemento: dict[str, Any]) -> str:
    """Deduz o tipo do campo pela tag, pelo type e pelo padrao do ServiceNow."""
    tag = str(elemento.get("tag") or "").lower()
    tipo = str(elemento.get("type") or "").lower()
    identificador = str(elemento.get("id") or "")

    if tag == "select":
        return "select"
    if tag == "textarea":
        return "textarea"
    if tipo == "checkbox":
        return "checkbox"
    # Campo de referencia do ServiceNow aparece como sys_display.<tabela>.<campo>.
    if identificador.startswith("sys_display."):
        return "reference"
    if tipo == "date":
        return "date"

    rotulo = normalize_label(str(elemento.get("label") or ""))
    if any(dica in rotulo for dica in DATE_HINTS):
        return "date"
    return "text"


def _find_action(
    elementos: list[dict[str, Any]], palavras: tuple[str, ...]
) -> dict[str, str] | None:
    """Encontra o botao de acao pelo texto visivel."""
    for elemento in elementos:
        texto = normalize_label(
            " ".join(str(elemento.get(chave) or "") for chave in ("text", "aria_label", "id"))
        )
        if elemento.get("tag") in {"button", "a", "input"} and any(p in texto for p in palavras):
            seletor = elemento.get("selector")
            if seletor:
                return {"selector": seletor, "by": "css"}
    return None


def _find_attachment(elementos: list[dict[str, Any]]) -> dict[str, str] | None:
    """Encontra o input de arquivo usado para anexos."""
    for elemento in elementos:
        if str(elemento.get("type") or "").lower() == "file" and elemento.get("selector"):
            return {"selector": str(elemento["selector"]), "by": "css"}
    return None
