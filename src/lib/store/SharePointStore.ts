import { Attachment, NewRequestInput, PostingRequest, RequestStatus, RequestType, StatusPatch } from "../types";
import { AttachmentDownload, RequestStore, UploadFile } from "./RequestStore";

// Persists each request as an item in a SharePoint List via Microsoft Graph,
// using app-only (client credentials) auth. Attached files (the JV) are stored
// in the site's default document library and referenced from the list item.
//
// List columns (internal names) -> domain fields:
//   Title          -> title          (default List column)
//   ReqType        -> type           ("reclass" | "accrual")
//   RequestorName  -> requestorName
//   RequestorEmail -> requestorEmail
//   Company        -> company
//   Period         -> period         (YYYY-MM)
//   Currency       -> currency
//   Reversal       -> reversal        (Yes/No)
//   ReversalDate   -> reversalDate
//   Justification  -> justification   (multiline)
//   LinesJson      -> lines           (multiline, serialized JSON)
//   AttachmentsJson-> attachments     (multiline, serialized JSON)
//   ReqStatus      -> status
//   Reviewer       -> reviewer
//   ReviewNote     -> reviewNote
//
// createdAt/updatedAt use the item's native createdDateTime/lastModifiedDateTime.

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

// Stored shape carries an extra driveItemId so we can download/delete the file.
interface StoredAttachment extends Attachment {
  driveItemId?: string;
}

const UPLOAD_FOLDER = "Reclass-Accrual-JV";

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
      return mapItem(await this.graph<GraphItem>(url));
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

  async addAttachment(id: string, file: UploadFile): Promise<Attachment | null> {
    const req = await this.get(id);
    if (!req) return null;
    const { siteId } = await this.resolveList();

    // Upload binary to the document library (simple upload, <4MB recommended).
    const safeName = file.name.replace(/[\\/:*?"<>|]/g, "_");
    const uploadUrl = `https://graph.microsoft.com/v1.0/sites/${siteId}/drive/root:/${UPLOAD_FOLDER}/${id}/${encodeURIComponent(safeName)}:/content`;
    const drive = await this.graph<{ id: string; webUrl: string; size: number }>(uploadUrl, {
      method: "PUT",
      headers: { "Content-Type": file.contentType || "application/octet-stream" },
      body: file.data as unknown as BodyInit,
    });

    const meta: StoredAttachment = {
      id: drive.id,
      driveItemId: drive.id,
      name: file.name,
      contentType: file.contentType,
      size: drive.size ?? file.data.length,
      uploadedAt: new Date().toISOString(),
      url: drive.webUrl,
    };

    const attachments = [...readAttachments(req), meta];
    await this.patchFields(id, { AttachmentsJson: JSON.stringify(attachments) });
    return meta;
  }

  async getAttachment(id: string, attachmentId: string): Promise<AttachmentDownload | null> {
    const req = await this.get(id);
    const meta = readAttachments(req).find((a) => a.id === attachmentId);
    if (!meta?.driveItemId) return null;
    const { siteId } = await this.resolveList();
    const token = await this.accessToken();
    const res = await fetch(
      `https://graph.microsoft.com/v1.0/sites/${siteId}/drive/items/${meta.driveItemId}/content`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!res.ok) return null;
    const data = Buffer.from(await res.arrayBuffer());
    return { name: meta.name, contentType: meta.contentType, data };
  }

  async removeAttachment(id: string, attachmentId: string): Promise<boolean> {
    const req = await this.get(id);
    if (!req) return false;
    const list = readAttachments(req);
    const meta = list.find((a) => a.id === attachmentId);
    if (!meta) return false;
    const { siteId } = await this.resolveList();
    if (meta.driveItemId) {
      await this.graph(`https://graph.microsoft.com/v1.0/sites/${siteId}/drive/items/${meta.driveItemId}`, {
        method: "DELETE",
      }).catch(() => undefined);
    }
    await this.patchFields(id, {
      AttachmentsJson: JSON.stringify(list.filter((a) => a.id !== attachmentId)),
    });
    return true;
  }

  // --- infra ---------------------------------------------------------------

  private async patchFields(id: string, fields: Record<string, unknown>): Promise<void> {
    const { siteId, listId } = await this.resolveList();
    await this.graph(
      `https://graph.microsoft.com/v1.0/sites/${siteId}/lists/${listId}/items/${id}/fields`,
      { method: "PATCH", body: JSON.stringify(fields) },
    );
  }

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
        throw new Error(`SharePoint List "${this.cfg.listName}" not found in the site.`);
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
      throw new Error(`Failed to obtain Azure AD token: ${res.status} ${await res.text()}`);
    }
    const json = (await res.json()) as { access_token: string; expires_in: number };
    this.token = { value: json.access_token, expiresAt: Date.now() + json.expires_in * 1000 };
    return this.token.value;
  }

  private async graph<T = unknown>(url: string, init: RequestInit = {}): Promise<T> {
    const token = await this.accessToken();
    const headers: Record<string, string> = {
      Authorization: `Bearer ${token}`,
      ...(init.headers as Record<string, string> | undefined),
    };
    if (init.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    const res = await fetch(url, { ...init, headers, cache: "no-store" });
    if (!res.ok) throw new GraphError(res.status, await res.text());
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
    AttachmentsJson: "[]",
    ReqStatus: status,
  };
}

function readAttachments(req: PostingRequest | null): StoredAttachment[] {
  return ((req?.attachments ?? []) as StoredAttachment[]) ?? [];
}

function mapItem(item: GraphItem): PostingRequest {
  const f = item.fields ?? {};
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
    lines: parseJson(f.LinesJson, []),
    attachments: parseJson(f.AttachmentsJson, []),
    status: (str(f.ReqStatus) as RequestStatus) || "submitted",
    reviewer: f.Reviewer ? str(f.Reviewer) : undefined,
    reviewNote: f.ReviewNote ? str(f.ReviewNote) : undefined,
    createdAt: item.createdDateTime,
    updatedAt: item.lastModifiedDateTime,
  };
}

function parseJson<T>(raw: unknown, fallback: T): T {
  try {
    return raw ? (JSON.parse(String(raw)) as T) : fallback;
  } catch {
    return fallback;
  }
}

function str(v: unknown): string {
  return v == null ? "" : String(v);
}
