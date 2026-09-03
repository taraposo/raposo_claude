# ariba-po-automation

Automacao da criacao de requisicoes e ordens de compra no SAP Ariba Buying a partir
de documentos PDF e Word.

## Como o fluxo funciona

No Ariba Buying a ordem de compra nao e criada diretamente. O caminho e este:

```
documento (PDF ou Word)
        |
        v
extracao  ->  requisicao estruturada  ->  validacao  ->  Ariba cria a PR
                                                              |
                                                     cadeia de aprovacao
                                                              |
                                                              v
                                                     Ariba emite o PO
```

O projeto cobre da leitura do documento ate a criacao da requisicao, e acompanha a
requisicao ate o PO aparecer. A aprovacao continua sendo do time de compras.

## Instalacao

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # preencha as credenciais
```

## Uso

```bash
# le os documentos e mostra o que foi entendido, sem enviar nada
ariba-po extract pedidos/ --output requisicoes.json

# roda extracao mais validacao e lista o que precisa de atencao
ariba-po check pedidos/pedido-notebooks.pdf

# cria as requisicoes no Ariba
ariba-po submit pedidos/ --connector api

# acompanha a requisicao ate o PO sair
ariba-po status PR-99001 --connector api

# monta o mapa de seletores do conector de navegador a partir da captura da tela
ariba-po seletores captura-ariba.json
```

Sem credencial nenhuma o projeto ja roda com `--connector dry_run`, que grava em
`out/` exatamente o payload que seria enviado. E a forma de validar regras de
negocio enquanto a liberacao da API nao sai.

O `.env.example` ja vem apontado para o realm `mars-child` no ambiente de teste
(`s1.stc`). Falta preencher as credenciais.

## Escolhas de arquitetura

**Conector plugavel.** Extracao, validacao e regras de compras nao conhecem o Ariba.
Elas falam com a interface `ProcurementConnector`, que tem tres implementacoes:

| Conector | Situacao | Quando usar |
| --- | --- | --- |
| `api` | pronto | Caminho principal. Exige application key, client id, secret e realm liberado |
| `ui` | parcial | Contingencia por navegador no Guided Buying. Sessao e login prontos, falta o mapa de seletores |
| `dry_run` | pronto | Desenvolvimento e testes. Grava o payload em disco sem chamar nada |

Trocar de conector e mudar uma variavel de ambiente. Nenhuma regra de negocio muda.

**Dois extratores.** `claude` envia o PDF nativo ao modelo e lida com layout livre,
tabela e documento sem padrao. `heuristic` le rotulos e tabelas do formulario interno
sem custo de API e serve de contingencia. Ambos entregam o mesmo modelo de dominio.

**Validacao antes de qualquer envio.** Erro bloqueia a submissao. Aviso deixa passar,
mas fica registrado. Requisicao com confianca de extracao abaixo do minimo espera
revisao humana, a menos que o operador use `--force`.

**Mapeamento do Ariba em um arquivo so.** Todos os nomes de campo do Ariba vivem em
`src/ariba_po/payloads.py`. Realms publicam versoes diferentes da API, entao o ajuste
fica concentrado em um lugar.

## Documentacao

- [`docs/arquitetura.md`](docs/arquitetura.md): camadas, contratos e como estender
- [`docs/ariba-api.md`](docs/ariba-api.md): o que pedir para a TI e como validar o acesso
- [`docs/conector-ui.md`](docs/conector-ui.md): o que falta para a automacao por tela
- [`docs/capturar-seletores.md`](docs/capturar-seletores.md): capturar os seletores da sua tela sem instalar nada

## Desenvolvimento

```bash
pytest          # testes
ruff check .    # lint
ruff format .   # formatacao
mypy            # tipos
```
