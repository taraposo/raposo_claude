import { NextRequest, NextResponse } from "next/server";
import { getStore } from "@/lib/store";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const MAX_BYTES = 15 * 1024 * 1024; // 15 MB

export async function POST(req: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;

  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return NextResponse.json({ errors: ["Expected multipart/form-data."] }, { status: 400 });
  }

  const file = form.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json({ errors: ["No file provided (field 'file')."] }, { status: 422 });
  }
  if (file.size === 0) {
    return NextResponse.json({ errors: ["Empty file."] }, { status: 422 });
  }
  if (file.size > MAX_BYTES) {
    return NextResponse.json({ errors: ["File exceeds the 15 MB limit."] }, { status: 413 });
  }

  const store = getStore();
  const attachment = await store.addAttachment(id, {
    name: file.name || "attachment",
    contentType: file.type || "application/octet-stream",
    data: Buffer.from(await file.arrayBuffer()),
  });
  if (!attachment) {
    return NextResponse.json({ errors: ["Request not found."] }, { status: 404 });
  }
  return NextResponse.json(attachment, { status: 201 });
}
