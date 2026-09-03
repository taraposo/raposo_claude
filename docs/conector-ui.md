# Conector de UI, contingencia por navegador

Este conector existe para o cenario em que a API nao e liberada. O fluxo de
preenchimento esta escrito em `src/ariba_po/connectors/ui_playwright.py`. Faltam duas
pecas que dependem da sua instancia e nao podem ser adivinhadas.

## 1. Mapa de seletores

Crie `ui_selectors.json` na raiz do projeto com os seletores CSS da sua tela:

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

## 2. Login

O metodo `_open_session` precisa da implementacao correspondente ao seu metodo de
autenticacao. SSO corporativo e o caso mais comum e costuma exigir reaproveitar um
`storage_state` do Playwright, gerado uma vez com login manual, em vez de digitar
usuario e senha a cada execucao.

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
