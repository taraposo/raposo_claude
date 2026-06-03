import { promises as fs } from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { NewRequestInput, PostingRequest, StatusPatch } from "../types";
import { RequestStore } from "./RequestStore";

// Store de desenvolvimento: persiste em .data/requests.json.
// Suficiente para rodar o app inteiro sem nenhuma credencial de SharePoint.
const DATA_DIR = path.join(process.cwd(), ".data");
const DATA_FILE = path.join(DATA_DIR, "requests.json");

// Serializa escritas concorrentes (read-modify-write) numa unica fila.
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
}

async function readAll(): Promise<PostingRequest[]> {
  try {
    const raw = await fs.readFile(DATA_FILE, "utf8");
    return JSON.parse(raw) as PostingRequest[];
  } catch (err: unknown) {
    if ((err as NodeJS.ErrnoException).code === "ENOENT") return [];
    throw err;
  }
}

// Aplica uma transformacao atomica sobre o arquivo inteiro.
function mutate(fn: (all: PostingRequest[]) => PostingRequest[]): Promise<void> {
  writeChain = writeChain.then(async () => {
    const all = await readAll();
    const next = fn(all);
    await fs.mkdir(DATA_DIR, { recursive: true });
    await fs.writeFile(DATA_FILE, JSON.stringify(next, null, 2), "utf8");
  });
  return writeChain as Promise<void>;
}
