import Link from "next/link";
import { getStore } from "@/lib/store";
import { REQUEST_TYPE_LABEL, STATUS_LABEL, sumDebits } from "@/lib/types";
import { formatMoney, formatDate } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const store = getStore();
  const requests = await store.list();

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Requests de lancamento</h1>
          <p>Reclassificacoes e accruals submetidos para revisao e lancamento.</p>
        </div>
        <Link href="/new" className="btn btn-primary">
          + Novo request
        </Link>
      </div>

      <div className="card">
        {requests.length === 0 ? (
          <div className="empty">
            Nenhum request ainda. <Link href="/new">Abrir o primeiro</Link>.
          </div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Titulo</th>
                <th>Tipo</th>
                <th>Empresa</th>
                <th>Periodo</th>
                <th className="num">Valor</th>
                <th>Solicitante</th>
                <th>Status</th>
                <th>Criado em</th>
              </tr>
            </thead>
            <tbody>
              {requests.map((r) => (
                <tr key={r.id}>
                  <td>
                    <Link href={`/requests/${r.id}`}>{r.title}</Link>
                  </td>
                  <td>
                    <span className="tag">{REQUEST_TYPE_LABEL[r.type]}</span>
                  </td>
                  <td>{r.company}</td>
                  <td>{r.period}</td>
                  <td className="num">{formatMoney(sumDebits(r.lines), r.currency)}</td>
                  <td>{r.requestorName}</td>
                  <td>
                    <span className={`badge badge-${r.status}`}>{STATUS_LABEL[r.status]}</span>
                  </td>
                  <td className="muted">{formatDate(r.createdAt)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
