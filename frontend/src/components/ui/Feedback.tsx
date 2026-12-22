import type { ReactNode, Ref } from "react";
import { Icon } from "@/components/icons/Icon";
import { copy } from "@/lib/copy";

type Content = { children: ReactNode };

export function Card({ children }: Content) {
  return (
    <div className="rounded-control border border-border bg-surface p-4">
      {children}
    </div>
  );
}

export function Badge({
  children,
  verified = false,
}: Content & { verified?: boolean }) {
  const tone = verified
    ? "border-verified-line bg-verified-bg text-verified"
    : "border-unknown-line bg-unknown-bg text-unknown";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-control border px-2 py-1 text-secondary ${tone}`}
    >
      <Icon name={verified ? "check" : "info"} />
      {children}
    </span>
  );
}

export function Alert({
  children,
  error = false,
  requestId,
  ref,
}: Content & {
  error?: boolean;
  requestId?: string;
  ref?: Ref<HTMLDivElement>;
}) {
  const tone = error
    ? "border-risk-line bg-risk-bg text-risk"
    : "border-unknown-line bg-unknown-bg text-unknown";
  return (
    <div
      role={error ? "alert" : "status"}
      tabIndex={-1}
      ref={ref}
      className={`flex gap-2 rounded-control border p-3 ${tone}`}
    >
      <Icon name={error ? "warning" : "info"} />
      <div className="min-w-0 wrap-anywhere">
        {children}
        {requestId && (
          <p className="mt-1 text-secondary">
            {copy.reference} <code>{requestId}</code>
          </p>
        )}
      </div>
    </div>
  );
}

export function Spinner() {
  return (
    <span role="status" className="inline-flex items-center gap-2">
      <Icon name="clock" />
      {copy.loading}
    </span>
  );
}

export function Skeleton() {
  return (
    <div aria-hidden="true" className="grid gap-2 py-2">
      <div className="h-4 bg-rule" />
      <div className="h-4 w-2/3 bg-rule" />
    </div>
  );
}
