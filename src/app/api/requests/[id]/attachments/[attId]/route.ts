import { NextRequest, NextResponse } from "next/server";
import { getStore } from "@/lib/store";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export async function GET(
  _req: NextRequest,
  ctx: { params: Promise<{ id: string; attId: string }> },
) {
  const { id, attId } = await ctx.params;
  const store = getStore();
  const file = await store.getAttachment(id, attId);
  if (!file) return NextResponse.json({ errors: ["Attachment not found."] }, { status: 404 });

  return new NextResponse(new Uint8Array(file.data), {
    status: 200,
    headers: {
      "Content-Type": file.contentType || "application/octet-stream",
      "Content-Disposition": `inline; filename="${encodeURIComponent(file.name)}"`,
      "Content-Length": String(file.data.length),
    },
  });
}

export async function DELETE(
  _req: NextRequest,
  ctx: { params: Promise<{ id: string; attId: string }> },
) {
  const { id, attId } = await ctx.params;
  const store = getStore();
  const ok = await store.removeAttachment(id, attId);
  if (!ok) return NextResponse.json({ errors: ["Attachment not found."] }, { status: 404 });
  return NextResponse.json({ ok: true });
}
