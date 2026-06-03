import { NextRequest, NextResponse } from "next/server";
import { getStore } from "@/lib/store";
import { canTransition, RequestStatus, STATUS_LABEL } from "@/lib/types";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const VALID_STATUS: RequestStatus[] = ["submitted", "approved", "rejected", "posted"];

export async function GET(_req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const store = getStore();
  const item = await store.get(id);
  if (!item) return NextResponse.json({ errors: ["Request not found."] }, { status: 404 });
  return NextResponse.json(item);
}

export async function PATCH(req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;

  let body: { status?: RequestStatus; reviewer?: string; reviewNote?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ errors: ["Invalid JSON."] }, { status: 400 });
  }

  if (!body.status || !VALID_STATUS.includes(body.status)) {
    return NextResponse.json({ errors: ["Invalid status."] }, { status: 422 });
  }

  const store = getStore();
  const current = await store.get(id);
  if (!current) return NextResponse.json({ errors: ["Request not found."] }, { status: 404 });

  // Approval gate: enforce the allowed status transitions server-side. A
  // request can only be POSTED once it has been APPROVED.
  if (current.status !== body.status && !canTransition(current.status, body.status)) {
    return NextResponse.json(
      {
        errors: [
          `Cannot move from "${STATUS_LABEL[current.status]}" to "${STATUS_LABEL[body.status]}".`,
        ],
      },
      { status: 409 },
    );
  }

  const updated = await store.updateStatus(id, {
    status: body.status,
    reviewer: body.reviewer?.trim() || undefined,
    reviewNote: body.reviewNote?.trim() || undefined,
  });
  if (!updated) return NextResponse.json({ errors: ["Request not found."] }, { status: 404 });
  return NextResponse.json(updated);
}
