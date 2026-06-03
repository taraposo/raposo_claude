// Domain model for accounting posting requests.

export type RequestType = "reclass" | "accrual";

export type RequestStatus = "submitted" | "approved" | "rejected" | "posted";

export const REQUEST_TYPE_LABEL: Record<RequestType, string> = {
  reclass: "Reclassification",
  accrual: "Accrual",
};

export const STATUS_LABEL: Record<RequestStatus, string> = {
  submitted: "Submitted",
  approved: "Approved",
  rejected: "Rejected",
  posted: "Posted",
};

// Allowed status transitions. A request can only be POSTED after it has been
// APPROVED — this is the core approval gate, enforced server-side.
export const ALLOWED_TRANSITIONS: Record<RequestStatus, RequestStatus[]> = {
  submitted: ["approved", "rejected"],
  approved: ["posted", "rejected"],
  rejected: ["submitted"],
  posted: [],
};

export function canTransition(from: RequestStatus, to: RequestStatus): boolean {
  return ALLOWED_TRANSITIONS[from]?.includes(to) ?? false;
}

// A journal line (double-entry): a debit or a credit against an account.
export interface JournalLine {
  account: string; // GL account
  costCenter?: string;
  description?: string;
  debit: number;
  credit: number;
}

// Metadata for an attached file (e.g. the Journal Voucher / JV).
export interface Attachment {
  id: string;
  name: string;
  contentType: string;
  size: number;
  uploadedAt: string; // ISO
  url?: string; // external URL (SharePoint document library), when applicable
}

export interface PostingRequest {
  id: string;
  type: RequestType;
  title: string;
  requestorName: string;
  requestorEmail: string;
  company: string; // legal entity / company
  period: string; // accounting period, e.g. "2026-06"
  currency: string; // e.g. "USD", "BRL"
  reversal: boolean; // accruals usually auto-reverse next period
  reversalDate?: string;
  justification: string;
  lines: JournalLine[];
  attachments: Attachment[];
  status: RequestStatus;
  reviewer?: string;
  reviewNote?: string;
  createdAt: string; // ISO
  updatedAt: string; // ISO
}

// Payload submitted by the form to create a request.
export interface NewRequestInput {
  type: RequestType;
  title: string;
  requestorName: string;
  requestorEmail: string;
  company: string;
  period: string;
  currency: string;
  reversal: boolean;
  reversalDate?: string;
  justification: string;
  lines: JournalLine[];
}

// Review patch (approve / reject / mark posted / reopen).
export interface StatusPatch {
  status: RequestStatus;
  reviewer?: string;
  reviewNote?: string;
}

// Calculation helpers --------------------------------------------------------

export function sumDebits(lines: JournalLine[]): number {
  return round2(lines.reduce((acc, l) => acc + (Number(l.debit) || 0), 0));
}

export function sumCredits(lines: JournalLine[]): number {
  return round2(lines.reduce((acc, l) => acc + (Number(l.credit) || 0), 0));
}

export function isBalanced(lines: JournalLine[]): boolean {
  return sumDebits(lines) === sumCredits(lines) && sumDebits(lines) > 0;
}

export function round2(n: number): number {
  return Math.round((n + Number.EPSILON) * 100) / 100;
}
