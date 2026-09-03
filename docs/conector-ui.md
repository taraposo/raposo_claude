# Conector de UI, contingencia por navegador

Este conector existe para o cenario em que a API nao e liberada. O fluxo de
preenchimento esta escrito em `src/ariba_po/connectors/ui_playwright.py`. Faltam duas
pecas que dependem da sua instancia e nao podem ser adivinhadas.

## 1. Mapa de seletores

O caminho rapido e capturar da propria tela, sem instalar nada. Veja
[`capturar-seletores.md`](capturar-seletores.md), que gera o arquivo abaixo sozinho.

Para montar a mao, o formato e este:

```json
{
  "login_user": "#UserName",
  "login_password": "#Password",
  "login_submit": "button[type=submit]",
  "create_requisition": "a[title='Criar requisicao']",
  "supplier": "input[name='supplier']",
  "cost_center": "input[name='costCenter']",
  "item_description": "input[name='description']",
  "item_quantity": "input[name='quantity']",
  "item_price": "input[name='price']",
  "add_item": "button#addItem",
  "submit_requisition": "button#submit",
  "requisition_id": ".requisition-id"
}
```

O conector recusa arquivos incompletos e diz quais chaves faltam.

A tela alvo e o Guided Buying, em `s1.stc.ariba.com/gb/?realm=mars-child`. Vale saber
que ele e uma aplicacao de pagina unica, com componentes gerados dinamicamente. Prefira
seletores estaveis, como `data-*` ou o texto visivel, em vez de classes geradas, que
mudam a cada atualizacao do Ariba.

## 2. Login

A sessao ja esta implementada. O conector abre o Chromium, reaproveita a sessao salva
em `ui_state.json` quando ela existe, e so cai para o formulario de login quando o campo
de usuario aparece na tela.

Se o seu realm aceita usuario e senha, preencha `ARIBA_UI_USER` e `ARIBA_UI_PASSWORD`.

Se o acesso e por SSO corporativo, que e o caso mais comum, gere o estado uma vez com
login manual:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    context.new_page().goto("https://s1.stc.ariba.com/gb/?realm=mars-child")
    input("Faca o login e depois pressione Enter aqui...")
    context.storage_state(path="ui_state.json")
```

O arquivo gerado guarda cookies de sessao. Ele nao entra no git, e o `.gitignore` ja
cobre isso.

## Instalacao

```bash
pip install -e ".[ui]"
playwright install chromium
```

## Limites

Automacao de tela quebra quando o Ariba muda o layout, e nao aguenta o mesmo volume da
API. Trate como ponte ate a liberacao das credenciais, nao como destino. As funcoes de
consulta de status e de busca de PO por tela nao foram implementadas de proposito: o
relatorio operacional do Ariba resolve melhor esse lado.
