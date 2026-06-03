# Portal de Reclass &amp; Accrual

Website onde as pessoas abrem **requests** para lançamentos contábeis de
**reclassificação (reclass)** e **accrual**, com fluxo de revisão
(submeter → aprovar/rejeitar → lançar). Os requests podem ser armazenados em
uma **SharePoint List** via Microsoft Graph.

Stack: **Next.js 15 (App Router) + React 19 + TypeScript**.

## O que o app faz

- Formulário de abertura de request com:
  - tipo (reclass / accrual), título, solicitante, empresa/entidade, período
    contábil, moeda, reversão automática (típica de accruals) e justificativa;
  - linhas de lançamento em **partida dobrada** (conta, centro de custo,
    débito, crédito) com **validação de balanço** (Σ débitos = Σ créditos).
- Listagem de todos os requests com status e valor.
- Tela de detalhe com **revisão**: aprovar, rejeitar, reabrir e marcar como
  lançado, registrando revisor e comentário.
- Camada de armazenamento isolada por trás de uma interface — dá pra rodar
  100% local (driver `mock`) e depois plugar o SharePoint sem mexer na UI.

## Rodando localmente (sem SharePoint)

```bash
npm install
npm run dev
# abre http://localhost:3000
```

Por padrão `STORAGE_DRIVER=mock`: os requests são gravados em
`.data/requests.json` (ignorado pelo git). Não precisa de nenhuma credencial.

## Arquitetura

```
src/
  app/
    page.tsx                 # lista de requests
    new/page.tsx             # formulário de novo request
    requests/[id]/page.tsx   # detalhe + revisão
    api/requests/            # rotas REST (GET/POST e GET/PATCH por id)
  components/
    ReviewActions.tsx        # ações de aprovar/rejeitar/lançar
  lib/
    types.ts                 # modelo de domínio + cálculos
    validation.ts            # validação (balanço, campos obrigatórios)
    format.ts                # formatação de moeda/data
    store/
      RequestStore.ts        # interface (contrato)
      MockStore.ts           # driver local (JSON em .data/)
      SharePointStore.ts     # driver SharePoint (Microsoft Graph)
      index.ts               # factory -> escolhe driver por env
```

A UI e as rotas só conhecem a interface `RequestStore`. Trocar o driver é só
mudar variáveis de ambiente — nenhum código de tela muda.

## Conectando ao SharePoint

A integração usa autenticação **app-only (client credentials)** via Microsoft
Graph. A escolha entre app-only e login delegado por usuário ficou em aberto;
hoje está implementado o app-only, que é o mais simples para os usuários (eles
não precisam logar com a conta Microsoft).

### 1. Registrar um app no Azure AD (Entra ID)

1. Portal Azure → **Microsoft Entra ID** → **App registrations** → **New
   registration**.
2. Anote o **Application (client) ID** e o **Directory (tenant) ID**.
3. **Certificates &amp; secrets** → crie um **client secret** e copie o valor.
4. **API permissions** → **Add a permission** → **Microsoft Graph** →
   **Application permissions** → adicione **`Sites.ReadWrite.All`** →
   **Grant admin consent**.

> Para reduzir o escopo, é possível usar `Sites.Selected` e conceder acesso
> apenas ao site específico — exige um passo extra de autorização do site.

### 2. Criar a SharePoint List

No site do SharePoint, crie uma List (ex.: **"Reclass e Accrual Requests"**)
com as colunas abaixo (os **nomes internos** precisam bater):

| Nome interno     | Tipo                          | Observação                         |
| ---------------- | ----------------------------- | ---------------------------------- |
| `Title`          | Texto (já existe na List)     | título do request                  |
| `ReqType`        | Texto / Choice                | `reclass` ou `accrual`             |
| `RequestorName`  | Texto                         |                                    |
| `RequestorEmail` | Texto                         |                                    |
| `Company`        | Texto                         | empresa / entidade                 |
| `Period`         | Texto                         | período contábil `AAAA-MM`         |
| `Currency`       | Texto                         | ex.: `BRL`, `USD`                  |
| `Reversal`       | Sim/Não (boolean)             | reversão automática                |
| `ReversalDate`   | Texto ou Data                 | data da reversão                   |
| `Justification`  | Texto multilinha              |                                    |
| `LinesJson`      | Texto multilinha              | linhas do lançamento (JSON)        |
| `ReqStatus`      | Texto / Choice                | `submitted/approved/rejected/posted` |
| `Reviewer`       | Texto                         |                                    |
| `ReviewNote`     | Texto multilinha              |                                    |

As datas de criação/atualização usam os campos nativos do item do SharePoint
(`Created` / `Modified`).

> Dica: ao criar uma coluna pela UI do SharePoint, o nome interno é gerado a
> partir do nome de exibição. Crie com esses nomes (sem espaços/acentos) para
> que o interno coincida, ou ajuste o mapeamento em `SharePointStore.ts`.

### 3. Configurar variáveis de ambiente

Copie `.env.example` para `.env.local` e preencha:

```bash
STORAGE_DRIVER=sharepoint
SP_TENANT_ID=...
SP_CLIENT_ID=...
SP_CLIENT_SECRET=...
SP_HOSTNAME=contoso.sharepoint.com
SP_SITE_PATH=/sites/Financas
SP_LIST_NAME=Reclass e Accrual Requests
```

Reinicie o app. Agora cada request submetido vira um item na SharePoint List,
e a listagem/detalhe leem direto de lá.

## Build de produção

```bash
npm run build
npm run start
```

Hospede em Vercel, Azure App Service, container, etc. Defina as variáveis de
ambiente acima no provedor. O driver `mock` grava em disco local e serve só
para desenvolvimento — em produção use `sharepoint`.

## Próximos passos sugeridos

- **Login delegado (SSO Microsoft)** caso queira vincular cada request ao
  usuário real e respeitar permissões do SharePoint.
- Anexos/documentos de suporte (Document Library do SharePoint).
- Notificações por e-mail/Teams quando um request muda de status.
- Exportação para Excel para o time financeiro.
