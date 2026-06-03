import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Portal de Reclass & Accrual",
  description: "Abertura de requests de lancamentos contabeis (reclass e accrual) com armazenamento em SharePoint.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <header className="site-header">
          <div className="inner">
            <Link href="/" className="brand">
              Portal <span>Reclass &amp; Accrual</span>
            </Link>
            <nav className="actions">
              <Link href="/" className="btn btn-ghost">
                Requests
              </Link>
              <Link href="/new" className="btn btn-primary">
                + Novo request
              </Link>
            </nav>
          </div>
        </header>
        <main className="container">{children}</main>
      </body>
    </html>
  );
}
