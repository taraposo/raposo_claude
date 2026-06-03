import { NextRequest, NextResponse } from "next/server";
import { getStore } from "@/lib/store";
import { validateNewRequest } from "@/lib/validation";
import { NewRequestInput } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET() {
  const store = getStore();
  const items = await store.list();
  return NextResponse.json(items);
}

export async function POST(req: NextRequest) {
  let body: Partial<NewRequestInput>;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ errors: ["JSON invalido."] }, { status: 400 });
  }

  const result = validateNewRequest(body);
  if (!result.ok) {
    return NextResponse.json({ errors: result.errors }, { status: 422 });
  }

  const store = getStore();
  const created = await store.create(normalize(body as NewRequestInput));
  return NextResponse.json(created, { status: 201 });
}

// Garante tipos e limpa campos antes de persistir.
function normalize(input: NewRequestInput): NewRequestInput {
  return {
    type: input.type,
    title: input.title.trim(),
    requestorName: input.requestorName.trim(),
    requestorEmail: input.requestorEmail.trim(),
    company: input.company.trim(),
    period: input.period.trim(),
    currency: input.currency.trim().toUpperCase(),
    reversal: Boolean(input.reversal),
    reversalDate: input.reversal ? input.reversalDate : undefined,
    justification: input.justification.trim(),
    lines: input.lines.map((l) => ({
      account: String(l.account).trim(),
      costCenter: l.costCenter?.trim() || undefined,
      description: l.description?.trim() || undefined,
      debit: Number(l.debit) || 0,
      credit: Number(l.credit) || 0,
    })),
  };
}
