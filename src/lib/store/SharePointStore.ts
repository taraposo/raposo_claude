import { NewRequestInput, PostingRequest, RequestStatus, RequestType, StatusPatch } from "../types";
import { RequestStore } from "./RequestStore";

// Implementacao que persiste cada request como um item de uma SharePoint List,
// usando a Microsoft Graph API com autenticacao app-only (client credentials).
//
// Mapeamento de colunas da List (nomes internos) -> campos do dominio:
//   Title          -> title         (coluna padrao da List)
//   ReqType        -> type          ("reclass" | "accrual")
//   RequestorName  -> requestorName
//   RequestorEmail -> requestorEmail
//   Company        -> company
//   Period         -> period        (AAAA-MM)
//   Currency       -> currency
//   Reversal       -> reversal       (Yes/No)
//   ReversalDate   -> reversalDate
//   Justification  -> justification  (multiline)
//   LinesJson      -> lines          (multiline, JSON serializado)
//   ReqStatus      -> status
//   Reviewer       -> reviewer
//   ReviewNote     -> reviewNote
//
// Datas createdAt/updatedAt usam os campos nativos do item (createdDateTime /
// lastModifiedDateTime).

interface SpConfig {
  tenantId: string;
  clientId: string;
  clientSecret: string;
  hostname: string;
  sitePath: string;
  listName: string;
}

interface GraphItem {
  id: string;
  createdDateTime: string;
  lastModifiedDateTime: string;
  fields: Record<string, unknown>;
}

export class SharePointStore implements RequestStore {
  private cfg: SpConfig;
  private token?: { value: string; expiresAt: number };
  private siteId?: string;
  private listId?: string;

  constructor(cfg: SpConfig) {
    this.cfg = cfg;
  }

  async list(): Promise<PostingRequest[]> {
    const { siteId, listId } = await this.resolveList();
    const url = `https://graph.microsoft.com/v1.0/sites/${siteId}/lists/${listId}/items?expand=fields&$top=200&$orderby=createdDateTime desc`;
    const data = await this.graph<{ value: GraphItem[] }>(url);
    return data.value.map(mapItem);
  }

  async get(id: string): Promise<PostingRequest | null> {
    const { siteId, listId } = await this.resolveList();
    const url = `https://graph.microsoft.com/v1.0/sites/${siteId}/lists/${listId}/items/${id}?expand=fields`;
    try {
      const item = await this.graph<GraphItem>(url);
      return mapItem(item);
    } catch (err) {
      if (err instanceof GraphError && err.status === 404) return null;
      throw err;
    }
  }

  async create(input: NewRequestInput): Promise<PostingRequest> {
    const { siteId, listId } = await this.resolveList();
    const url = `https://graph.microsoft.com/v1.0/sites/${siteId}/lists/${listId}/items`;
    const fields = toFields(input, "submitted");
    const item = await this.graph<GraphItem>(url, {
      method: "POST",
      body: JSON.stringify({ fields }),
    });
    return mapItem(item);
  }

  async updateStatus(id: string, patch: StatusPatch): Promise<PostingRequest | null> {
    const { siteId, listId } = await this.resolveList();
    const url = `https://graph.microsoft.com/v1.0/sites/${siteId}/lists/${listId}/items/${id}/fields`;
    const fields: Record<string, unknown> = { ReqStatus: patch.status };
    if (patch.reviewer !== undefined) fields.Reviewer = patch.reviewer;
    if (patch.reviewNote !== undefined) fields.ReviewNote = patch.reviewNote;
    try {
      await this.graph(url, { method: "PATCH", body: JSON.stringify(fields) });
    } catch (err) {
      if (err instanceof GraphError && err.status === 404) return null;
      throw err;
    }
    return this.get(id);
  }

  // --- infra ---------------------------------------------------------------

  private async resolveList(): Promise<{ siteId: string; listId: string }> {
    if (!this.siteId) {
      const siteUrl = `https://graph.microsoft.com/v1.0/sites/${this.cfg.hostname}:${this.cfg.sitePath}`;
      const site = await this.graph<{ id: string }>(siteUrl);
      this.siteId = site.id;
    }
    if (!this.listId) {
      const listsUrl = `https://graph.microsoft.com/v1.0/sites/${this.siteId}/lists?$filter=displayName eq '${this.cfg.listName.replace(/'/g, "''")}'`;
      const lists = await this.graph<{ value: { id: string }[] }>(listsUrl);
      if (!lists.value.length) {
        throw new Error(`SharePoint List "${this.cfg.listName}" nao encontrada no site.`);
      }
      this.listId = lists.value[0].id;
    }
    return { siteId: this.siteId, listId: this.listId };
  }

  private async accessToken(): Promise<string> {
    if (this.token && this.token.expiresAt > Date.now() + 60_000) {
      return this.token.value;
    }
    const tokenUrl = `https://login.microsoftonline.com/${this.cfg.tenantId}/oauth2/v2.0/token`;
    const body = new URLSearchParams({
      client_id: this.cfg.clientId,
      client_secret: this.cfg.clientSecret,
      scope: "https://graph.microsoft.com/.default",
      grant_type: "client_credentials",
    });
    const res = await fetch(tokenUrl, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    if (!res.ok) {
      throw new Error(`Falha ao obter token do Azure AD: ${res.status} ${await res.text()}`);
    }
    const json = (await res.json()) as { access_token: string; expires_in: number };
    this.token = {
      value: json.access_token,
      expiresAt: Date.now() + json.expires_in * 1000,
    };
    return this.token.value;
  }

  private async graph<T = unknown>(url: string, init: RequestInit = {}): Promise<T> {
    const token = await this.accessToken();
    const res = await fetch(url, {
      ...init,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
      cache: "no-store",
    });
    if (!res.ok) {
      throw new GraphError(res.status, await res.text());
    }
    if (res.status === 204) return undefined as T;
    return (await res.json()) as T;
  }
}

class GraphError extends Error {
  constructor(public status: number, body: string) {
    super(`Graph API error ${status}: ${body}`);
  }
}

function toFields(input: NewRequestInput, status: RequestStatus): Record<string, unknown> {
  return {
    Title: input.title,
    ReqType: input.type,
    RequestorName: input.requestorName,
    RequestorEmail: input.requestorEmail,
    Company: input.company,
    Period: input.period,
    Currency: input.currency,
    Reversal: input.reversal,
    ReversalDate: input.reversalDate ?? null,
    Justification: input.justification,
    LinesJson: JSON.stringify(input.lines),
    ReqStatus: status,
  };
}

function mapItem(item: GraphItem): PostingRequest {
  const f = item.fields ?? {};
  let lines: PostingRequest["lines"] = [];
  try {
    lines = f.LinesJson ? JSON.parse(String(f.LinesJson)) : [];
  } catch {
    lines = [];
  }
  return {
    id: item.id,
    title: str(f.Title),
    type: (str(f.ReqType) as RequestType) || "reclass",
    requestorName: str(f.RequestorName),
    requestorEmail: str(f.RequestorEmail),
    company: str(f.Company),
    period: str(f.Period),
    currency: str(f.Currency),
    reversal: Boolean(f.Reversal),
    reversalDate: f.ReversalDate ? str(f.ReversalDate) : undefined,
    justification: str(f.Justification),
    lines,
    status: (str(f.ReqStatus) as RequestStatus) || "submitted",
    reviewer: f.Reviewer ? str(f.Reviewer) : undefined,
    reviewNote: f.ReviewNote ? str(f.ReviewNote) : undefined,
    createdAt: item.createdDateTime,
    updatedAt: item.lastModifiedDateTime,
  };
}

function str(v: unknown): string {
  return v == null ? "" : String(v);
}
