import { NewRequestInput, PostingRequest, StatusPatch } from "../types";

// Contrato unico para qualquer backend de persistencia. A UI e as rotas de
// API so conhecem esta interface; trocar de "mock" para "sharepoint" nao
// muda nada na aplicacao.
export interface RequestStore {
  list(): Promise<PostingRequest[]>;
  get(id: string): Promise<PostingRequest | null>;
  create(input: NewRequestInput): Promise<PostingRequest>;
  updateStatus(id: string, patch: StatusPatch): Promise<PostingRequest | null>;
}
