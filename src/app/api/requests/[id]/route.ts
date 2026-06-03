import { NextRequest, NextResponse } from "next/server";
import { getStore } from "@/lib/store";
import { RequestStatus, StatusPatch } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const VALID_STATUS: RequestStatus[] = ["submitted", "approved", "rejected", "posted"];

export async function GET(_req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const store = getStore();
  const item = await store.get(id);
  if (!item) return NextResponse.json({ errors: ["Request nao encontrado."] }, { status: 404 });
  return NextResponse.json(item);
}

export async function PATCH(req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;

  let body: Partial<StatusPatch>;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ errors: ["JSON invalido."] }, { status: 400 });
  }

  if (!body.status || !VALID_STATUS.includes(body.status)) {
    return NextResponse.json({ errors: ["Status invalido."] }, { status: 422 });
  }

  const store = getStore();
  const updated = await store.updateStatus(id, {
    status: body.status,
    reviewer: body.reviewer?.trim() || undefined,
    reviewNote: body.reviewNote?.trim() || undefined,
  });
  if (!updated) return NextResponse.json({ errors: ["Request nao encontrado."] }, { status: 404 });
  return NextResponse.json(updated);
}
