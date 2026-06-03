import { NewRequestInput, JournalLine, isBalanced } from "./types";

export interface ValidationResult {
  ok: boolean;
  errors: string[];
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PERIOD_RE = /^\d{4}-(0[1-9]|1[0-2])$/; // YYYY-MM

// Valida o payload de criacao de um request. Roda no servidor (fonte da
// verdade) e tambem pode ser reaproveitada no cliente.
export function validateNewRequest(input: Partial<NewRequestInput>): ValidationResult {
  const errors: string[] = [];

  if (input.type !== "reclass" && input.type !== "accrual") {
    errors.push("Tipo invalido (use 'reclass' ou 'accrual').");
  }
  if (!nonEmpty(input.title)) errors.push("Titulo e obrigatorio.");
  if (!nonEmpty(input.requestorName)) errors.push("Nome do solicitante e obrigatorio.");
  if (!input.requestorEmail || !EMAIL_RE.test(input.requestorEmail)) {
    errors.push("E-mail do solicitante invalido.");
  }
  if (!nonEmpty(input.company)) errors.push("Empresa/entidade e obrigatoria.");
  if (!input.period || !PERIOD_RE.test(input.period)) {
    errors.push("Periodo deve estar no formato AAAA-MM.");
  }
  if (!nonEmpty(input.currency)) errors.push("Moeda e obrigatoria.");
  if (!nonEmpty(input.justification)) errors.push("Justificativa e obrigatoria.");

  const lines = Array.isArray(input.lines) ? input.lines : [];
  if (lines.length === 0) {
    errors.push("Inclua ao menos uma linha de lancamento.");
  }
  lines.forEach((line, i) => {
    errors.push(...validateLine(line, i));
  });

  if (lines.length > 0 && !isBalanced(lines)) {
    errors.push("O lancamento deve estar balanceado (total de debitos = total de creditos, e maior que zero).");
  }

  if (input.reversal && !nonEmpty(input.reversalDate)) {
    errors.push("Data de reversao e obrigatoria quando 'reverter' esta marcado.");
  }

  return { ok: errors.length === 0, errors };
}

function validateLine(line: JournalLine, index: number): string[] {
  const errs: string[] = [];
  const n = index + 1;
  if (!nonEmpty(line.account)) errs.push(`Linha ${n}: conta contabil e obrigatoria.`);
  const debit = Number(line.debit) || 0;
  const credit = Number(line.credit) || 0;
  if (debit < 0 || credit < 0) errs.push(`Linha ${n}: valores nao podem ser negativos.`);
  if (debit > 0 && credit > 0) {
    errs.push(`Linha ${n}: preencha apenas debito OU credito, nao os dois.`);
  }
  if (debit === 0 && credit === 0) {
    errs.push(`Linha ${n}: informe um valor de debito ou credito.`);
  }
  return errs;
}

function nonEmpty(v: unknown): boolean {
  return typeof v === "string" && v.trim().length > 0;
}
