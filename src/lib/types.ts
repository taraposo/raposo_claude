// Modelo de dominio dos requests de lancamento contabil.

export type RequestType = "reclass" | "accrual";

export type RequestStatus = "submitted" | "approved" | "rejected" | "posted";

export const REQUEST_TYPE_LABEL: Record<RequestType, string> = {
  reclass: "Reclassificacao",
  accrual: "Accrual",
};

export const STATUS_LABEL: Record<RequestStatus, string> = {
  submitted: "Submetido",
  approved: "Aprovado",
  rejected: "Rejeitado",
  posted: "Lancado",
};

// Uma linha do lancamento (partida dobrada): debito e credito em contas.
export interface JournalLine {
  account: string; // conta contabil (GL account)
  costCenter?: string; // centro de custo
  description?: string;
  debit: number;
  credit: number;
}

export interface PostingRequest {
  id: string;
  type: RequestType;
  title: string;
  requestorName: string;
  requestorEmail: string;
  company: string; // entidade / empresa
  period: string; // periodo contabil, ex: "2026-06"
  currency: string; // ex: "BRL", "USD"
  reversal: boolean; // accruals normalmente revertem no periodo seguinte
  reversalDate?: string; // data da reversao (quando reversal = true)
  justification: string;
  lines: JournalLine[];
  status: RequestStatus;
  reviewer?: string;
  reviewNote?: string;
  createdAt: string; // ISO
  updatedAt: string; // ISO
}

// Payload enviado pelo formulario para criar um request.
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

// Patch de revisao (aprovar / rejeitar / marcar como lancado).
export interface StatusPatch {
  status: RequestStatus;
  reviewer?: string;
  reviewNote?: string;
}

// Helpers de calculo --------------------------------------------------------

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
