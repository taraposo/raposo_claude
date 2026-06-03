# Reclass &amp; Accrual Portal

A web portal where people open **requests** for accounting **reclassification
(reclass)** and **accrual** journal entries, with an enforced **approval
workflow** (submit → approve/reject → post) and **Journal Voucher (JV)
attachments**. Requests can be stored in a **SharePoint List**.

Stack: **Next.js 15 (App Router) + React 19 + TypeScript**.

## What it does

- Request intake form with:
  - type (reclass / accrual), title, requestor, company/entity, accounting
    period, currency, auto-reverse (typical for accruals) and justification;
  - **double-entry** journal lines (account, cost center, debit, credit) with
    **balance validation** (Σ debits = Σ credits).
- List of all requests with status and amount.
- Request detail with an **approval flow**: approve, reject, reopen and mark as
  posted, recording reviewer and note.
  - **Approval gate:** a request can only be **posted after it is approved** —
    enforced server-side, not just in the UI.
- **Attachments:** upload the Journal Voucher and supporting documents to each
  request.
- Storage is isolated behind an interface — runs 100% locally (driver `mock`)
  and plugs into SharePoint without touching the UI.

## Run locally (no SharePoint)

```bash
npm install
npm run dev
# open http://localhost:3000
```

By default `STORAGE_DRIVER=mock`: requests are written to `.data/requests.json`
and uploaded files to `.data/attachments/` (both git-ignored). No credentials
required.

## Presentation

`presentation.html` is a **self-contained slide deck** (no external
dependencies, screenshots embedded) to present the tool in a meeting. Just open
it in any browser and use the ← → arrow keys.

## Architecture

```
src/
  app/
    page.tsx                 # request list
    new/page.tsx             # new request form
    requests/[id]/page.tsx   # detail + approval flow + attachments
    api/requests/            # REST routes (GET/POST, GET/PATCH by id,
                             #   attachments upload/download/delete)
  components/
    ReviewActions.tsx        # approve/reject/post actions
    Attachments.tsx          # JV upload / download / remove
  lib/
    types.ts                 # domain model, status transitions, calculations
    validation.ts            # validation (balance, required fields)
    format.ts                # money/date/size formatting
    store/
      RequestStore.ts        # interface (contract)
      MockStore.ts           # local driver (JSON + files in .data/)
      SharePointStore.ts     # SharePoint driver (Microsoft Graph)
      index.ts               # factory -> picks driver by env
```

The UI and API routes only know the `RequestStore` interface. Switching drivers
is just environment variables — no screen code changes.

### Approval gate

Allowed status transitions live in `ALLOWED_TRANSITIONS` (`types.ts`) and are
checked in `PATCH /api/requests/[id]`:

```
submitted → approved | rejected
approved  → posted | rejected
rejected  → submitted (reopen)
posted    → (final)
```

A `posted` status is only reachable from `approved`, so nothing can be posted
without approval.

## Connecting to SharePoint

The integration uses **app-only (client credentials)** auth via Microsoft
Graph. (Whether to use app-only vs. per-user Microsoft sign-in is still open;
app-only is implemented today and is simplest for end users.)

### 1. Register an app in Azure AD (Entra ID)

1. Azure Portal → **Microsoft Entra ID** → **App registrations** → **New
   registration**.
2. Note the **Application (client) ID** and the **Directory (tenant) ID**.
3. **Certificates &amp; secrets** → create a **client secret** and copy the value.
4. **API permissions** → **Add a permission** → **Microsoft Graph** →
   **Application permissions** → add **`Sites.ReadWrite.All`** → **Grant admin
   consent**. (To narrow scope, `Sites.Selected` can be used and granted to the
   specific site.)

### 2. Create the SharePoint List

In the SharePoint site, create a List (e.g. **"Reclass and Accrual Requests"**)
with the columns below (the **internal names** must match):

| Internal name     | Type                          | Notes                                |
| ----------------- | ----------------------------- | ------------------------------------ |
| `Title`           | Text (already on the List)    | request title                        |
| `ReqType`         | Text / Choice                 | `reclass` or `accrual`               |
| `RequestorName`   | Text                          |                                      |
| `RequestorEmail`  | Text                          |                                      |
| `Company`         | Text                          | company / entity                     |
| `Period`          | Text                          | accounting period `YYYY-MM`          |
| `Currency`        | Text                          | e.g. `USD`, `BRL`                    |
| `Reversal`        | Yes/No (boolean)              | auto-reverse                         |
| `ReversalDate`    | Text or Date                  | reversal date                        |
| `Justification`   | Multiline text                |                                      |
| `LinesJson`       | Multiline text                | journal lines (JSON)                 |
| `AttachmentsJson` | Multiline text                | attachment metadata (JSON)           |
| `ReqStatus`       | Text / Choice                 | `submitted/approved/rejected/posted` |
| `Reviewer`        | Text                          |                                      |
| `ReviewNote`      | Multiline text                |                                      |

Uploaded JV files are stored in the site's default **document library** under
`Reclass-Accrual-JV/<requestId>/`, and referenced from `AttachmentsJson`.
Created/updated timestamps use the item's native `Created` / `Modified` fields.

### 3. Configure environment variables

Copy `.env.example` to `.env.local` and fill in:

```bash
STORAGE_DRIVER=sharepoint
SP_TENANT_ID=...
SP_CLIENT_ID=...
SP_CLIENT_SECRET=...
SP_HOSTNAME=contoso.sharepoint.com
SP_SITE_PATH=/sites/Finance
SP_LIST_NAME=Reclass and Accrual Requests
```

Restart the app. Every submitted request becomes an item in the SharePoint
List, and the list/detail views read straight from it.

## Production build

```bash
npm run build
npm run start
```

Host on Vercel, Azure App Service, a container, etc. Set the variables above in
the provider. The `mock` driver writes to local disk and is for development
only — use `sharepoint` in production.

## Suggested next steps

- **Delegated sign-in (Microsoft SSO)** to tie each request to the real user
  and respect SharePoint permissions.
- Email / Teams notifications on status changes.
- Reporting and Excel export for the finance team.
