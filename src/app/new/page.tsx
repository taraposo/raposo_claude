"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { JournalLine, NewRequestInput, RequestType, round2 } from "@/lib/types";
import { formatMoney } from "@/lib/format";

type LineForm = {
  account: string;
  costCenter: string;
  description: string;
  debit: string;
  credit: string;
};

const emptyLine = (): LineForm => ({
  account: "",
  costCenter: "",
  description: "",
  debit: "",
  credit: "",
});

const currentPeriod = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
};

export default function NewRequestPage() {
  const router = useRouter();

  const [type, setType] = useState<RequestType>("reclass");
  const [title, setTitle] = useState("");
  const [requestorName, setRequestorName] = useState("");
  const [requestorEmail, setRequestorEmail] = useState("");
  const [company, setCompany] = useState("");
  const [period, setPeriod] = useState(currentPeriod());
  const [currency, setCurrency] = useState("USD");
  const [reversal, setReversal] = useState(false);
  const [reversalDate, setReversalDate] = useState("");
  const [justification, setJustification] = useState("");
  const [lines, setLines] = useState<LineForm[]>([emptyLine(), emptyLine()]);

  const [errors, setErrors] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const totals = useMemo(() => {
    const debit = round2(lines.reduce((a, l) => a + (parseFloat(l.debit) || 0), 0));
    const credit = round2(lines.reduce((a, l) => a + (parseFloat(l.credit) || 0), 0));
    return { debit, credit, balanced: debit === credit && debit > 0 };
  }, [lines]);

  const updateLine = (i: number, patch: Partial<LineForm>) => {
    setLines((prev) => prev.map((l, idx) => (idx === i ? { ...l, ...patch } : l)));
  };
  const addLine = () => setLines((prev) => [...prev, emptyLine()]);
  const removeLine = (i: number) =>
    setLines((prev) => (prev.length <= 1 ? prev : prev.filter((_, idx) => idx !== i)));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrors([]);

    const payload: NewRequestInput = {
      type,
      title,
      requestorName,
      requestorEmail,
      company,
      period,
      currency,
      reversal,
      reversalDate: reversal ? reversalDate : undefined,
      justification,
      lines: lines
        .filter((l) => l.account || l.debit || l.credit)
        .map<JournalLine>((l) => ({
          account: l.account,
          costCenter: l.costCenter || undefined,
          description: l.description || undefined,
          debit: parseFloat(l.debit) || 0,
          credit: parseFloat(l.credit) || 0,
        })),
    };

    setSubmitting(true);
    try {
      const res = await fetch("/api/requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const created = await res.json();
        router.push(`/requests/${created.id}`);
        router.refresh();
        return;
      }
      const data = await res.json().catch(() => ({}));
      setErrors(data.errors ?? ["Failed to save the request."]);
      setSubmitting(false);
    } catch {
      setErrors(["Network error while submitting the request."]);
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>New request</h1>
          <p>Open a reclassification or accrual request for review and posting.</p>
        </div>
      </div>

      {errors.length > 0 && (
        <div className="alert alert-error">
          Please fix the items below:
          <ul>
            {errors.map((er, i) => (
              <li key={i}>{er}</li>
            ))}
          </ul>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="card" style={{ padding: 24 }}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="type">Request type</label>
              <select id="type" value={type} onChange={(e) => setType(e.target.value as RequestType)}>
                <option value="reclass">Reclassification</option>
                <option value="accrual">Accrual</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="title">Title</label>
              <input
                id="title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Reclass of Q2 marketing expenses"
              />
            </div>

            <div className="field">
              <label htmlFor="reqName">Requestor</label>
              <input id="reqName" value={requestorName} onChange={(e) => setRequestorName(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="reqEmail">Requestor email</label>
              <input
                id="reqEmail"
                type="email"
                value={requestorEmail}
                onChange={(e) => setRequestorEmail(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="company">Company / Entity</label>
              <input id="company" value={company} onChange={(e) => setCompany(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="period">Accounting period (YYYY-MM)</label>
              <input id="period" value={period} onChange={(e) => setPeriod(e.target.value)} placeholder="2026-06" />
            </div>

            <div className="field">
              <label htmlFor="currency">Currency</label>
              <input
                id="currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                maxLength={3}
              />
            </div>
            <div className="field">
              <label>Auto-reverse</label>
              <label style={{ fontWeight: 400, display: "flex", gap: 8, alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={reversal}
                  onChange={(e) => setReversal(e.target.checked)}
                  style={{ width: "auto" }}
                />
                Reverse this entry (typical for accruals)
              </label>
            </div>

            {reversal && (
              <div className="field">
                <label htmlFor="reversalDate">Reversal date</label>
                <input
                  id="reversalDate"
                  type="date"
                  value={reversalDate}
                  onChange={(e) => setReversalDate(e.target.value)}
                />
              </div>
            )}

            <div className="field full">
              <label htmlFor="justification">Justification</label>
              <textarea
                id="justification"
                value={justification}
                onChange={(e) => setJustification(e.target.value)}
                placeholder="Explain the reason for the entry, references, supporting documents, etc."
              />
            </div>
          </div>

          <div className="section-title">Journal lines</div>
          <table className="data lines-table">
            <thead>
              <tr>
                <th style={{ width: "20%" }}>Account</th>
                <th style={{ width: "16%" }}>Cost center</th>
                <th>Description</th>
                <th style={{ width: "15%" }} className="num">
                  Debit
                </th>
                <th style={{ width: "15%" }} className="num">
                  Credit
                </th>
                <th style={{ width: 40 }} />
              </tr>
            </thead>
            <tbody>
              {lines.map((line, i) => (
                <tr key={i}>
                  <td>
                    <input value={line.account} onChange={(e) => updateLine(i, { account: e.target.value })} />
                  </td>
                  <td>
                    <input value={line.costCenter} onChange={(e) => updateLine(i, { costCenter: e.target.value })} />
                  </td>
                  <td>
                    <input value={line.description} onChange={(e) => updateLine(i, { description: e.target.value })} />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      className="num"
                      value={line.debit}
                      onChange={(e) => updateLine(i, { debit: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      className="num"
                      value={line.credit}
                      onChange={(e) => updateLine(i, { credit: e.target.value })}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => removeLine(i)}
                      title="Remove line"
                      style={{ padding: "4px 9px" }}
                    >
                      &times;
                    </button>
                  </td>
                </tr>
              ))}
              <tr className="balance-row">
                <td colSpan={3}>
                  Total{" "}
                  <span className={totals.balanced ? "balance-ok" : "balance-bad"}>
                    {totals.balanced ? "(balanced)" : "(not balanced)"}
                  </span>
                </td>
                <td className="num">{formatMoney(totals.debit, currency)}</td>
                <td className="num">{formatMoney(totals.credit, currency)}</td>
                <td />
              </tr>
            </tbody>
          </table>

          <div style={{ marginTop: 12 }}>
            <button type="button" className="btn btn-ghost" onClick={addLine}>
              + Add line
            </button>
          </div>

          <p className="muted" style={{ marginTop: 16, fontSize: 13 }}>
            You can attach the Journal Voucher (JV) after submitting, on the request page.
          </p>

          <div className="actions" style={{ marginTop: 16, justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-ghost" onClick={() => router.push("/")}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit request"}
            </button>
          </div>
        </div>
      </form>
    </>
  );
}
