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
          <h1>Posting requests</h1>
          <p>Reclassifications and accruals submitted for review and posting.</p>
        </div>
        <Link href="/new" className="btn btn-primary">
          + New request
        </Link>
      </div>

      <div className="card">
        {requests.length === 0 ? (
          <div className="empty">
            No requests yet. <Link href="/new">Open the first one</Link>.
          </div>
        ) : (
          <table className="data">
            <thead>
              <tr>
                <th>Title</th>
                <th>Type</th>
                <th>Company</th>
                <th>Period</th>
                <th className="num">Amount</th>
                <th>Requestor</th>
                <th>Status</th>
                <th>Created</th>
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
