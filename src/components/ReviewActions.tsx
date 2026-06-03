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
        setError((data.errors ?? ["Erro ao atualizar."]).join(" "));
        setBusy(false);
        return;
      }
      router.refresh();
      setBusy(false);
    } catch {
      setError("Falha de rede.");
      setBusy(false);
    }
  }

  const isFinal = status === "posted";
  if (isFinal) {
    return <p className="muted">Request lancado. Nenhuma acao adicional disponivel.</p>;
  }

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="form-grid" style={{ marginBottom: 16 }}>
        <div className="field">
          <label htmlFor="reviewer">Revisor</label>
          <input id="reviewer" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="reviewNote">Comentario da revisao</label>
          <input id="reviewNote" value={reviewNote} onChange={(e) => setReviewNote(e.target.value)} />
        </div>
      </div>
      <div className="actions">
        {status === "submitted" && (
          <>
            <button className="btn btn-success" disabled={busy} onClick={() => patch("approved")}>
              Aprovar
            </button>
            <button className="btn btn-danger" disabled={busy} onClick={() => patch("rejected")}>
              Rejeitar
            </button>
          </>
        )}
        {status === "approved" && (
          <button className="btn btn-primary" disabled={busy} onClick={() => patch("posted")}>
            Marcar como lancado
          </button>
        )}
        {status === "rejected" && (
          <button className="btn btn-ghost" disabled={busy} onClick={() => patch("submitted")}>
            Reabrir (voltar para submetido)
          </button>
        )}
      </div>
    </div>
  );
}
