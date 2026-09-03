# Acesso a API do SAP Ariba

## A instancia identificada

O endereco da tela e `s1.stc.ariba.com/gb/?realm=mars-child`, e ele ja diz tres coisas:

| Pedaco | O que significa |
| --- | --- |
| `s1` | Datacenter S1. A base da API varia por datacenter e precisa ser confirmada |
| `stc` | Ambiente de teste. E o lugar certo para os primeiros envios |
| `/gb/` | Guided Buying, a interface nova de compras |
| `realm=mars-child` | Realm da empresa. O sufixo child indica realm filho de uma estrutura pai e filho |

Duas consequencias praticas. A primeira: o endereco da tela nao e o endereco da API,
entao `ARIBA_BASE_URL` continua precisando de confirmacao junto a TI. A segunda: em
estrutura de realm pai e filho, toda chamada precisa levar o realm filho explicitamente,
que e o que o conector faz ao anexar `realm=mars-child` em cada requisicao.

## O que pedir para a TI

O conector `api` precisa de quatro coisas. Sem qualquer uma delas ele falha na
inicializacao, de proposito, para nao quebrar no meio de um lote.

| Item | Onde nasce | Variavel |
| --- | --- | --- |
| Application key | Aplicacao registrada no SAP Business Accelerator Hub | `ARIBA_API_KEY` |
| Client id | Gerado junto com a aplicacao | `ARIBA_CLIENT_ID` |
| Client secret | Gerado junto com a aplicacao | `ARIBA_CLIENT_SECRET` |
| Realm | Identificador da instancia da empresa | `ARIBA_REALM` |

O pedido a TI costuma ser este: registrar uma aplicacao no SAP Business Accelerator
Hub, solicitar a aprovacao do administrador do Ariba para o realm de teste, e depois
promover a mesma aplicacao para producao. A promocao gera credenciais novas, entao vale
manter dois arquivos `.env`.

## Autenticacao

O fluxo e OAuth 2.0 client credentials. O `client_id` e o `client_secret` vao em Basic
auth no endpoint de token, e a application key vai no cabecalho `apiKey` de toda
chamada de negocio. O conector cacheia o token ate um minuto antes da expiracao
anunciada e renova sozinho quando o Ariba devolve 401.

## Endpoints

Os caminhos ficam em variaveis de ambiente porque mudam por familia de API e por
realm:

```
ARIBA_REQUISITION_PATH=/procurement/requisition/v1/prod/requisitions
ARIBA_PURCHASE_ORDER_PATH=/procurement/purchaseorder/v1/prod/orders
```

Confirme os dois na documentacao publicada para o seu realm antes de usar em producao.
O corpo enviado esta em `src/ariba_po/payloads.py`, que e o unico arquivo que conhece
nomes de campo do Ariba. Se o seu realm usar outra versao da API, o ajuste e ali.

## Como validar o acesso

```bash
# 1. o token sai?
curl -u "$ARIBA_CLIENT_ID:$ARIBA_CLIENT_SECRET" \
  -d grant_type=client_credentials \
  "$ARIBA_OAUTH_URL"

# 2. o realm responde?
curl -H "Authorization: Bearer <token>" -H "apiKey: $ARIBA_API_KEY" \
  "$ARIBA_BASE_URL$ARIBA_REQUISITION_PATH?realm=$ARIBA_REALM&limit=1"

# 3. o projeto fecha o ciclo?
ariba-po submit samples/requisicao-exemplo.txt -e heuristic --connector api --force
```

Comece sempre pelo realm de teste. Uma requisicao criada por engano em producao entra
na cadeia de aprovacao real.

## Enquanto o acesso nao sai

O conector `dry_run` roda sem credencial e grava em `out/` o payload que seria enviado.
Da para fechar extracao, validacao e regras de negocio, e depois so trocar
`ARIBA_CONNECTOR=api`.
