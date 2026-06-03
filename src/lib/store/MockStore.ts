import { promises as fs } from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { Attachment, NewRequestInput, PostingRequest, StatusPatch } from "../types";
import {
  AttachmentDownload,
  RequestStore,
  UploadFile,
} from "./RequestStore";

// Development store: persists to .data/requests.json and saves uploaded files
// under .data/attachments/. Enough to run the whole app with no SharePoint
// credentials.
const DATA_DIR = path.join(process.cwd(), ".data");
const DATA_FILE = path.join(DATA_DIR, "requests.json");
const FILES_DIR = path.join(DATA_DIR, "attachments");

// Serialize concurrent read-modify-write into a single queue.
let writeChain: Promise<unknown> = Promise.resolve();

export class MockStore implements RequestStore {
  async list(): Promise<PostingRequest[]> {
    const all = await readAll();
    return all.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  }

  async get(id: string): Promise<PostingRequest | null> {
    const all = await readAll();
    return all.find((r) => r.id === id) ?? null;
  }

  async create(input: NewRequestInput): Promise<PostingRequest> {
    const now = new Date().toISOString();
    const record: PostingRequest = {
      ...input,
      id: randomUUID(),
      attachments: [],
      status: "submitted",
      createdAt: now,
      updatedAt: now,
    };
    await mutate((all) => {
      all.push(record);
      return all;
    });
    return record;
  }

  async updateStatus(id: string, patch: StatusPatch): Promise<PostingRequest | null> {
    let updated: PostingRequest | null = null;
    await mutate((all) => {
      const idx = all.findIndex((r) => r.id === id);
      if (idx === -1) return all;
      updated = {
        ...all[idx],
        status: patch.status,
        reviewer: patch.reviewer ?? all[idx].reviewer,
        reviewNote: patch.reviewNote ?? all[idx].reviewNote,
        updatedAt: new Date().toISOString(),
      };
      all[idx] = updated;
      return all;
    });
    return updated;
  }

  async addAttachment(id: string, file: UploadFile): Promise<Attachment | null> {
    const attachmentId = randomUUID();
    const dir = path.join(FILES_DIR, id);
    await fs.mkdir(dir, { recursive: true });
    await fs.writeFile(path.join(dir, attachmentId), file.data);

    const meta: Attachment = {
      id: attachmentId,
      name: file.name,
      contentType: file.contentType,
      size: file.data.length,
      uploadedAt: new Date().toISOString(),
    };

    let found = false;
    await mutate((all) => {
      const idx = all.findIndex((r) => r.id === id);
      if (idx === -1) return all;
      found = true;
      all[idx].attachments = [...(all[idx].attachments ?? []), meta];
      all[idx].updatedAt = new Date().toISOString();
      return all;
    });
    if (!found) {
      await fs.rm(path.join(dir, attachmentId), { force: true });
      return null;
    }
    return meta;
  }

  async getAttachment(id: string, attachmentId: string): Promise<AttachmentDownload | null> {
    const req = await this.get(id);
    const meta = req?.attachments.find((a) => a.id === attachmentId);
    if (!meta) return null;
    try {
      const data = await fs.readFile(path.join(FILES_DIR, id, attachmentId));
      return { name: meta.name, contentType: meta.contentType, data };
    } catch {
      return null;
    }
  }

  async removeAttachment(id: string, attachmentId: string): Promise<boolean> {
    let removed = false;
    await mutate((all) => {
      const idx = all.findIndex((r) => r.id === id);
      if (idx === -1) return all;
      const before = all[idx].attachments?.length ?? 0;
      all[idx].attachments = (all[idx].attachments ?? []).filter((a) => a.id !== attachmentId);
      removed = (all[idx].attachments.length ?? 0) < before;
      if (removed) all[idx].updatedAt = new Date().toISOString();
      return all;
    });
    if (removed) {
      await fs.rm(path.join(FILES_DIR, id, attachmentId), { force: true });
    }
    return removed;
  }
}

async function readAll(): Promise<PostingRequest[]> {
  try {
    const raw = await fs.readFile(DATA_FILE, "utf8");
    const all = JSON.parse(raw) as PostingRequest[];
    // Backfill attachments for records created before the field existed.
    return all.map((r) => ({ ...r, attachments: r.attachments ?? [] }));
  } catch (err: unknown) {
    if ((err as NodeJS.ErrnoException).code === "ENOENT") return [];
    throw err;
  }
}

// Apply an atomic transformation over the whole file.
function mutate(fn: (all: PostingRequest[]) => PostingRequest[]): Promise<void> {
  writeChain = writeChain.then(async () => {
    const all = await readAll();
    const next = fn(all);
    await fs.mkdir(DATA_DIR, { recursive: true });
    await fs.writeFile(DATA_FILE, JSON.stringify(next, null, 2), "utf8");
  });
  return writeChain as Promise<void>;
}
