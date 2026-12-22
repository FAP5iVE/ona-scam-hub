import type { Metadata } from "next";
import type { ReactNode } from "react";
import { copy, demoNotice } from "@/lib/copy";
import "./globals.css";

export const metadata: Metadata = { title: copy.name };

export const dynamic = "force-dynamic";

export default function RootLayout({ children }: { children: ReactNode }) {
  const notice = demoNotice(process.env["APP_ENV"]);
  return (
    <html lang="en">
      <body className="mx-auto max-w-measure bg-bg px-4 font-sans text-text sm:px-6">
        <a
          className="sr-only text-link underline focus:not-sr-only focus:mt-2 focus:inline-flex focus:min-h-target focus:items-center"
          href="#main"
        >
          {copy.skip}
        </a>
        <header className="border-b border-rule py-4">
          {notice && <p className="border-b border-rule py-2">{notice}</p>}
          <p className="font-semibold">{copy.name}</p>
          <p lang="ny" className="text-caption text-muted">
            {copy.tagline}
          </p>
        </header>
        <main id="main" tabIndex={-1} className="py-6">
          {children}
        </main>
        <footer className="border-t border-rule py-4 text-caption text-muted">
          {copy.testing}
        </footer>
      </body>
    </html>
  );
}
