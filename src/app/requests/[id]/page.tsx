import Link from "next/link";
import { notFound } from "next/navigation";
import { getStore } from "@/lib/store";
import {
  REQUEST_TYPE_LABEL,
  STATUS_LABEL,
  sumCredits,
  sumDebits,
} from "@/lib/types";
import { formatMoney, formatDate } from "@/lib/format";
import ReviewActions from "@/components/ReviewActions";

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
            &larr; Voltar
          </Link>
          <h1 style={{ marginTop: 6 }}>{r.title}</h1>
          <p>
            <span className="tag">{REQUEST_TYPE_LABEL[r.type]}</span>{" "}
            <span className={`badge badge-${r.status}`}>{STATUS_LABEL[r.status]}</span>
          </p>
        </div>
      </div>

      <div className="card" style={{ padding: 24, marginBottom: 20 }}>
        <div className="detail-grid">
          <Item label="Empresa / Entidade" value={r.company} />
          <Item label="Periodo" value={r.period} />
          <Item label="Moeda" value={r.currency} />
          <Item label="Solicitante" value={r.requestorName} />
          <Item label="E-mail" value={r.requestorEmail} />
          <Item label="Reversao" value={r.reversal ? `Sim${r.reversalDate ? ` (${r.reversalDate})` : ""}` : "Nao"} />
          <Item label="Criado em" value={formatDate(r.createdAt)} />
          <Item label="Atualizado em" value={formatDate(r.updatedAt)} />
          {r.reviewer && <Item label="Revisor" value={r.reviewer} />}
        </div>

        <div className="section-title">Justificativa</div>
        <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{r.justification}</p>

        {r.reviewNote && (
          <>
            <div className="section-title">Comentario da revisao</div>
            <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{r.reviewNote}</p>
          </>
        )}
      </div>

      <div className="card" style={{ padding: 0, marginBottom: 20 }}>
        <table className="data">
          <thead>
            <tr>
              <th>Conta</th>
              <th>Centro de custo</th>
              <th>Descricao</th>
              <th className="num">Debito</th>
              <th className="num">Credito</th>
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

      <div className="card" style={{ padding: 24 }}>
        <div className="section-title" style={{ marginTop: 0 }}>
          Revisao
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
