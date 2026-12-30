import { headers } from "next/headers";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { copy, demoNotice } from "@/lib/copy";
import { Header } from "@/components/layout/Header";
import { Footer, SkipLink } from "@/components/layout/Shell";
import { Role } from "@/lib/schemas/auth";
import { QueryProvider } from "@/lib/query/provider";
import "./globals.css";

const site = process.env["NEXT_PUBLIC_SITE_URL"];
export const metadata: Metadata = {
  title: copy.name,
  metadataBase: site ? new URL(site) : null,
};
export const dynamic = "force-dynamic";

export default async function RootLayout({
  children,
}: {
  children: ReactNode;
}) {
  const incoming = await headers();
  const role = Role.safeParse(incoming.get("x-ona-role")).data;
  const userId = incoming.get("x-ona-user-id");
  return (
    <html lang="en">
      <body className="mx-auto max-w-measure bg-bg px-4 font-sans text-body leading-normal text-text sm:px-6">
        <SkipLink />
        <Header
          notice={demoNotice(process.env["APP_ENV"])}
          {...(role && userId ? { identity: { role, id: userId } } : {})}
        />
        <main id="main" tabIndex={-1} className="py-6">
          <QueryProvider>{children}</QueryProvider>
        </main>
        <Footer />
      </body>
    </html>
  );
}
