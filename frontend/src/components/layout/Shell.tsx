import Link from "next/link";
import { copy } from "@/lib/copy";

export function SkipLink() {
  return (
    <a
      className="sr-only min-h-0 min-w-0 focus:not-sr-only focus:mt-2 focus:inline-flex focus:min-h-target focus:min-w-target"
      href="#main"
    >
      {copy.skip}
    </a>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-rule py-4 text-caption text-muted">
      <div className="flex gap-4 text-secondary">
        <Link href="/">{copy.home}</Link>
        <a href="#top">{copy.top}</a>
      </div>
      <p>{copy.testing}</p>
      <p>{copy.legal}</p>
    </footer>
  );
}
