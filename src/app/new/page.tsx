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
  const [currency, setCurrency] = useState("BRL");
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
      setErrors(data.errors ?? ["Erro ao salvar o request."]);
      setSubmitting(false);
    } catch {
      setErrors(["Falha de rede ao enviar o request."]);
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Novo request</h1>
          <p>Abra um pedido de reclassificacao ou accrual para revisao e lancamento.</p>
        </div>
      </div>

      {errors.length > 0 && (
        <div className="alert alert-error">
          Corrija os itens abaixo:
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
              <label htmlFor="type">Tipo de request</label>
              <select id="type" value={type} onChange={(e) => setType(e.target.value as RequestType)}>
                <option value="reclass">Reclassificacao</option>
                <option value="accrual">Accrual</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="title">Titulo</label>
              <input
                id="title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Ex: Reclass de despesas de marketing Q2"
              />
            </div>

            <div className="field">
              <label htmlFor="reqName">Solicitante</label>
              <input id="reqName" value={requestorName} onChange={(e) => setRequestorName(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="reqEmail">E-mail do solicitante</label>
              <input
                id="reqEmail"
                type="email"
                value={requestorEmail}
                onChange={(e) => setRequestorEmail(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="company">Empresa / Entidade</label>
              <input id="company" value={company} onChange={(e) => setCompany(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="period">Periodo contabil (AAAA-MM)</label>
              <input id="period" value={period} onChange={(e) => setPeriod(e.target.value)} placeholder="2026-06" />
            </div>

            <div className="field">
              <label htmlFor="currency">Moeda</label>
              <input
                id="currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                maxLength={3}
              />
            </div>
            <div className="field">
              <label>Reversao automatica</label>
              <label style={{ fontWeight: 400, display: "flex", gap: 8, alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={reversal}
                  onChange={(e) => setReversal(e.target.checked)}
                  style={{ width: "auto" }}
                />
                Reverter este lancamento (tipico em accruals)
              </label>
            </div>

            {reversal && (
              <div className="field">
                <label htmlFor="reversalDate">Data da reversao</label>
                <input
                  id="reversalDate"
                  type="date"
                  value={reversalDate}
                  onChange={(e) => setReversalDate(e.target.value)}
                />
              </div>
            )}

            <div className="field full">
              <label htmlFor="justification">Justificativa</label>
              <textarea
                id="justification"
                value={justification}
                onChange={(e) => setJustification(e.target.value)}
                placeholder="Explique o motivo do lancamento, referencias, documentos de suporte, etc."
              />
            </div>
          </div>

          <div className="section-title">Linhas do lancamento</div>
          <table className="data lines-table">
            <thead>
              <tr>
                <th style={{ width: "20%" }}>Conta</th>
                <th style={{ width: "16%" }}>Centro de custo</th>
                <th>Descricao</th>
                <th style={{ width: "15%" }} className="num">
                  Debito
                </th>
                <th style={{ width: "15%" }} className="num">
                  Credito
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
                      title="Remover linha"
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
                    {totals.balanced ? "(balanceado)" : "(nao balanceado)"}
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
              + Adicionar linha
            </button>
          </div>

          <div className="actions" style={{ marginTop: 24, justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-ghost" onClick={() => router.push("/")}>
              Cancelar
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Enviando..." : "Submeter request"}
            </button>
          </div>
        </div>
      </form>
    </>
  );
}
