"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { RequestStatus } from "@/lib/types";

export default function ReviewActions({
  id,
  status,
}: {
  id: string;
  status: RequestStatus;
}) {
  const router = useRouter();
  const [reviewer, setReviewer] = useState("");
  const [reviewNote, setReviewNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function patch(next: RequestStatus) {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/requests/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: next, reviewer, reviewNote }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        setError((data.errors ?? ["Update failed."]).join(" "));
        setBusy(false);
        return;
      }
      router.refresh();
      setBusy(false);
    } catch {
      setError("Network error.");
      setBusy(false);
    }
  }

  if (status === "posted") {
    return <p className="muted">Request posted. No further actions available.</p>;
  }

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="form-grid" style={{ marginBottom: 16 }}>
        <div className="field">
          <label htmlFor="reviewer">Reviewer</label>
          <input id="reviewer" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="reviewNote">Review note</label>
          <input id="reviewNote" value={reviewNote} onChange={(e) => setReviewNote(e.target.value)} />
        </div>
      </div>
      <div className="actions">
        {status === "submitted" && (
          <>
            <button className="btn btn-success" disabled={busy} onClick={() => patch("approved")}>
              Approve
            </button>
            <button className="btn btn-danger" disabled={busy} onClick={() => patch("rejected")}>
              Reject
            </button>
          </>
        )}
        {status === "approved" && (
          <>
            <button className="btn btn-primary" disabled={busy} onClick={() => patch("posted")}>
              Mark as posted
            </button>
            <button className="btn btn-danger" disabled={busy} onClick={() => patch("rejected")}>
              Reject
            </button>
          </>
        )}
        {status === "rejected" && (
          <button className="btn btn-ghost" disabled={busy} onClick={() => patch("submitted")}>
            Reopen (back to submitted)
          </button>
        )}
      </div>
      {status === "submitted" && (
        <p className="muted" style={{ marginTop: 12, fontSize: 13 }}>
          This entry can only be posted after it is approved.
        </p>
      )}
    </div>
  );
}
