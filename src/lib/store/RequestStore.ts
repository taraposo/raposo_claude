import { Attachment, NewRequestInput, PostingRequest, StatusPatch } from "../types";

// Raw file received on upload, ready to be persisted by a driver.
export interface UploadFile {
  name: string;
  contentType: string;
  data: Buffer;
}

// Binary payload returned when downloading an attachment.
export interface AttachmentDownload {
  name: string;
  contentType: string;
  data: Buffer;
}

// Single contract for any persistence backend. The UI and API routes only know
// this interface; switching from "mock" to "sharepoint" changes nothing else.
export interface RequestStore {
  list(): Promise<PostingRequest[]>;
  get(id: string): Promise<PostingRequest | null>;
  create(input: NewRequestInput): Promise<PostingRequest>;
  updateStatus(id: string, patch: StatusPatch): Promise<PostingRequest | null>;

  // Attachments (e.g. the Journal Voucher / JV).
  addAttachment(id: string, file: UploadFile): Promise<Attachment | null>;
  getAttachment(id: string, attachmentId: string): Promise<AttachmentDownload | null>;
  removeAttachment(id: string, attachmentId: string): Promise<boolean>;
}
