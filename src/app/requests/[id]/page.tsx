import Link from "next/link";
import { notFound } from "next/navigation";
import { getStore } from "@/lib/store";
import {
  REQUEST_TYPE_LABEL,
  RequestStatus,
  STATUS_LABEL,
  sumCredits,
  sumDebits,
} from "@/lib/types";
import { formatMoney, formatDate } from "@/lib/format";
import ReviewActions from "@/components/ReviewActions";
import Attachments from "@/components/Attachments";

export const dynamic = "force-dynamic";

export default async function RequestDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const store = getStore();
  const r = await store.get(id);
  if (!r) notFound();

  const debit = sumDebits(r.lines);
  const credit = sumCredits(r.lines);

  return (
    <>
      <div className="page-head">
        <div>
          <Link href="/" className="muted">
            &larr; Back
          </Link>
          <h1 style={{ marginTop: 6 }}>{r.title}</h1>
          <p>
            <span className="tag">{REQUEST_TYPE_LABEL[r.type]}</span>{" "}
            <span className={`badge badge-${r.status}`}>{STATUS_LABEL[r.status]}</span>
          </p>
        </div>
      </div>

      <Stepper status={r.status} />

      <div className="card" style={{ padding: 24, marginBottom: 20 }}>
        <div className="detail-grid">
          <Item label="Company / Entity" value={r.company} />
          <Item label="Period" value={r.period} />
          <Item label="Currency" value={r.currency} />
          <Item label="Requestor" value={r.requestorName} />
          <Item label="Email" value={r.requestorEmail} />
          <Item label="Reversal" value={r.reversal ? `Yes${r.reversalDate ? ` (${r.reversalDate})` : ""}` : "No"} />
          <Item label="Created" value={formatDate(r.createdAt)} />
          <Item label="Updated" value={formatDate(r.updatedAt)} />
          {r.reviewer && <Item label="Reviewer" value={r.reviewer} />}
        </div>

        <div className="section-title">Justification</div>
        <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{r.justification}</p>

        {r.reviewNote && (
          <>
            <div className="section-title">Review note</div>
            <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{r.reviewNote}</p>
          </>
        )}
      </div>

      <div className="card" style={{ padding: 0, marginBottom: 20 }}>
        <table className="data">
          <thead>
            <tr>
              <th>Account</th>
              <th>Cost center</th>
              <th>Description</th>
              <th className="num">Debit</th>
              <th className="num">Credit</th>
            </tr>
          </thead>
          <tbody>
            {r.lines.map((l, i) => (
              <tr key={i}>
                <td>{l.account}</td>
                <td>{l.costCenter || "-"}</td>
                <td>{l.description || "-"}</td>
                <td className="num">{l.debit ? formatMoney(l.debit, r.currency) : "-"}</td>
                <td className="num">{l.credit ? formatMoney(l.credit, r.currency) : "-"}</td>
              </tr>
            ))}
            <tr className="balance-row">
              <td colSpan={3}>Total</td>
              <td className="num">{formatMoney(debit, r.currency)}</td>
              <td className="num">{formatMoney(credit, r.currency)}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card" style={{ padding: 24, marginBottom: 20 }}>
        <div className="section-title" style={{ marginTop: 0 }}>
          Journal Voucher &amp; attachments
        </div>
        <Attachments requestId={r.id} attachments={r.attachments} />
      </div>

      <div className="card" style={{ padding: 24 }}>
        <div className="section-title" style={{ marginTop: 0 }}>
          Approval
        </div>
        <ReviewActions id={r.id} status={r.status} />
      </div>
    </>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return (
    <div className="item">
      <label>{label}</label>
      <div className="value">{value || "-"}</div>
    </div>
  );
}

// Visual approval flow: Submitted -> Approved -> Posted (Rejected shown apart).
function Stepper({ status }: { status: RequestStatus }) {
  const steps: { key: RequestStatus; label: string }[] = [
    { key: "submitted", label: "Submitted" },
    { key: "approved", label: "Approved" },
    { key: "posted", label: "Posted" },
  ];
  const order: RequestStatus[] = ["submitted", "approved", "posted"];
  const currentIdx = order.indexOf(status);
  const rejected = status === "rejected";

  return (
    <div className="stepper">
      {steps.map((s, i) => {
        const done = !rejected && currentIdx >= i;
        const active = !rejected && currentIdx === i;
        return (
          <div key={s.key} className={`step ${done ? "done" : ""} ${active ? "active" : ""}`}>
            <span className="dot">{done ? "✓" : i + 1}</span>
            <span className="step-label">{s.label}</span>
            {i < steps.length - 1 && <span className="bar" />}
          </div>
        );
      })}
      {rejected && <span className="badge badge-rejected" style={{ marginLeft: 12 }}>Rejected</span>}
    </div>
  );
}
