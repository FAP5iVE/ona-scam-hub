"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { sessionEndedEvent } from "@/lib/api/client";
import { getQueryClient } from "@/lib/query/provider";
import { Icon } from "@/components/icons/Icon";
import { authCopy, copy, pages } from "@/lib/copy";

const links = [
  { href: "/", label: copy.home },
  { href: "/feed", label: pages.feed.title },
  { href: "/how-it-works", label: copy.howItWorks },
];

const roleLinks = {
  visitor: [{ href: "/login", label: pages.login.title }],
  reporter: [
    { href: "/account", label: pages.account.title },
    { href: "/report", label: pages.report.title },
  ],
  merchant: [
    { href: "/account", label: pages.account.title },
    { href: "/report", label: pages.report.title },
    { href: "/merchant/dashboard", label: pages.merchantDashboard.title },
  ],
  moderator: [{ href: "/mod", label: pages.moderation.title }],
  admin: [
    { href: "/admin", label: pages.admin.title },
    { href: "/mod", label: pages.moderation.title },
  ],
};

type NavRole = keyof typeof roleLinks;

export function Nav({ role = "visitor" }: { role?: NavRole }) {
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [signoutError, setSignoutError] = useState(false);
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  return (
    <nav
      className="text-right"
      onKeyDown={(event) => {
        if (open && event.key === "Escape") {
          setOpen(false);
          toggle.current?.focus();
        }
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <button
        type="button"
        ref={toggle}
        className="inline-flex min-h-target items-center gap-1 rounded-control border border-border px-2 sm:hidden"
        aria-expanded={open}
        aria-controls="links"
        onClick={() => setOpen(!open)}
      >
        {copy.menu}
        <Icon name="chevron" />
      </button>
      <ul
        id="links"
        className={
          open
            ? "flex flex-col sm:flex-row sm:flex-wrap sm:justify-end sm:gap-x-4"
            : "hidden sm:flex sm:flex-wrap sm:justify-end sm:gap-x-4"
        }
      >
        {[...links, ...roleLinks[role]].map(({ href, label }) => (
          <li key={href}>
            <Link prefetch={false} href={href} onClick={() => setOpen(false)}>
              {label}
            </Link>
          </li>
        ))}
        {role !== "visitor" && (
          <li>
            <button
              type="button"
              className="min-h-target text-link underline"
              disabled={signingOut}
              onClick={async () => {
                setSigningOut(true);
                setSignoutError(false);
                try {
                  const response = await fetch("/api/auth/logout", {
                    method: "POST",
                    cache: "no-store",
                    redirect: "error",
                  });
                  if (!response.ok) throw new Error("Logout unavailable");
                  getQueryClient().clear();
                  router.replace("/");
                  router.refresh();
                } catch {
                  setSignoutError(true);
                } finally {
                  setSigningOut(false);
                }
              }}
            >
              {authCopy.logout}
            </button>
            {signoutError && <p role="alert">{copy.error}</p>}
          </li>
        )}
      </ul>
    </nav>
  );
}

export function Header({
  notice,
  identity,
}: {
  notice: string | null;
  identity?: { role: Exclude<NavRole, "visitor">; id: string };
}) {
  const path = usePathname();
  const router = useRouter();
  useEffect(() => {
    const refresh = () => router.refresh();
    window.addEventListener(sessionEndedEvent, refresh);
    return () => window.removeEventListener(sessionEndedEvent, refresh);
  }, [router]);
  const session = identity ? identity.id + ":" + identity.role : null;
  const priorSession = useRef(session);
  useEffect(() => {
    if (priorSession.current !== session) {
      getQueryClient().clear();
      priorSession.current = session;
    }
  }, [session]);
  return (
    <header id="top" tabIndex={-1} className="border-b border-rule">
      {notice && <p className="border-b border-rule py-2">{notice}</p>}
      <div className="flex items-start justify-between gap-2 py-4">
        <div className="flex min-w-0 items-center gap-1 sm:block sm:shrink-0">
          <picture className="shrink-0">
            <source
              media="(min-width: 40rem)"
              srcSet="/brand/ona-horizontal.svg"
              width={107}
              height={32}
            />
            <img
              src="/brand/ona-icon.svg"
              alt=""
              width={40}
              height={40}
              className="size-10 sm:h-auto sm:w-44"
            />
          </picture>
          <div className="min-w-0 wrap-anywhere sm:pl-3">
            <p className="font-semibold sm:sr-only">{copy.name}</p>
            {path === "/" && (
              <p lang="ny" className="text-caption text-muted">
                {copy.tagline}
              </p>
            )}
          </div>
        </div>
        <Nav key={path} role={identity?.role ?? "visitor"} />
      </div>
    </header>
  );
}
