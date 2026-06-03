import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Reclass & Accrual Portal",
  description: "Open requests for accounting reclass and accrual postings, stored in SharePoint.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <div className="inner">
            <Link href="/" className="brand">
              Reclass &amp; Accrual <span>Portal</span>
            </Link>
            <nav className="actions">
              <Link href="/" className="btn btn-ghost">
                Requests
              </Link>
              <Link href="/new" className="btn btn-primary">
                + New request
              </Link>
            </nav>
          </div>
        </header>
        <main className="container">{children}</main>
      </body>
    </html>
  );
}
