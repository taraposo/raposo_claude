import { NewRequestInput, JournalLine, isBalanced } from "./types";

export interface ValidationResult {
  ok: boolean;
  errors: string[];
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PERIOD_RE = /^\d{4}-(0[1-9]|1[0-2])$/; // YYYY-MM

// Validates the create payload. Runs on the server (source of truth) and can
// be reused on the client.
export function validateNewRequest(input: Partial<NewRequestInput>): ValidationResult {
  const errors: string[] = [];

  if (input.type !== "reclass" && input.type !== "accrual") {
    errors.push("Invalid type (use 'reclass' or 'accrual').");
  }
  if (!nonEmpty(input.title)) errors.push("Title is required.");
  if (!nonEmpty(input.requestorName)) errors.push("Requestor name is required.");
  if (!input.requestorEmail || !EMAIL_RE.test(input.requestorEmail)) {
    errors.push("Requestor email is invalid.");
  }
  if (!nonEmpty(input.company)) errors.push("Company / entity is required.");
  if (!input.period || !PERIOD_RE.test(input.period)) {
    errors.push("Period must be in YYYY-MM format.");
  }
  if (!nonEmpty(input.currency)) errors.push("Currency is required.");
  if (!nonEmpty(input.justification)) errors.push("Justification is required.");

  const lines = Array.isArray(input.lines) ? input.lines : [];
  if (lines.length === 0) {
    errors.push("Add at least one journal line.");
  }
  lines.forEach((line, i) => {
    errors.push(...validateLine(line, i));
  });

  if (lines.length > 0 && !isBalanced(lines)) {
    errors.push("The entry must be balanced (total debits = total credits, and greater than zero).");
  }

  if (input.reversal && !nonEmpty(input.reversalDate)) {
    errors.push("Reversal date is required when 'auto-reverse' is checked.");
  }

  return { ok: errors.length === 0, errors };
}

function validateLine(line: JournalLine, index: number): string[] {
  const errs: string[] = [];
  const n = index + 1;
  if (!nonEmpty(line.account)) errs.push(`Line ${n}: account is required.`);
  const debit = Number(line.debit) || 0;
  const credit = Number(line.credit) || 0;
  if (debit < 0 || credit < 0) errs.push(`Line ${n}: amounts cannot be negative.`);
  if (debit > 0 && credit > 0) {
    errs.push(`Line ${n}: fill in either debit OR credit, not both.`);
  }
  if (debit === 0 && credit === 0) {
    errs.push(`Line ${n}: enter a debit or credit amount.`);
  }
  return errs;
}

function nonEmpty(v: unknown): boolean {
  return typeof v === "string" && v.trim().length > 0;
}
