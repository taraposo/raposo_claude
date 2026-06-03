"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Attachment } from "@/lib/types";
import { formatBytes, formatDate } from "@/lib/format";

export default function Attachments({
  requestId,
  attachments,
}: {
  requestId: string;
  attachments: Attachment[];
}) {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`/api/requests/${requestId}/attachments`, {
        method: "POST",
        body: fd,
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        setError((data.errors ?? ["Upload failed."]).join(" "));
      } else {
        router.refresh();
      }
    } catch {
      setError("Network error during upload.");
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function remove(attId: string) {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/requests/${requestId}/attachments/${attId}`, {
        method: "DELETE",
      });
      if (!res.ok) setError("Failed to remove attachment.");
      else router.refresh();
    } catch {
      setError("Network error.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      {attachments.length === 0 ? (
        <p className="muted" style={{ margin: "0 0 12px" }}>
          No files attached yet. Attach the Journal Voucher (JV) and any supporting documents.
        </p>
      ) : (
        <ul className="attach-list">
          {attachments.map((a) => (
            <li key={a.id}>
              <span className="attach-icon" aria-hidden>
                📄
              </span>
              <a
                href={`/api/requests/${requestId}/attachments/${a.id}`}
                target="_blank"
                rel="noreferrer"
                className="attach-name"
              >
                {a.name}
              </a>
              <span className="muted attach-meta">
                {formatBytes(a.size)} · {formatDate(a.uploadedAt)}
              </span>
              <button
                className="btn btn-ghost"
                style={{ padding: "3px 9px" }}
                disabled={busy}
                onClick={() => remove(a.id)}
                title="Remove"
              >
                &times;
              </button>
            </li>
          ))}
        </ul>
      )}

      <input
        ref={inputRef}
        type="file"
        style={{ display: "none" }}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) upload(f);
        }}
      />
      <button className="btn btn-ghost" disabled={busy} onClick={() => inputRef.current?.click()}>
        {busy ? "Uploading..." : "+ Attach JV / document"}
      </button>
    </div>
  );
}
