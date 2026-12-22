import type { ComponentProps } from "react";
import { copy } from "@/lib/copy";
import { Spinner } from "./Feedback";

export function Button({
  type = "button",
  pending = false,
  disabled,
  children,
  ...props
}: ComponentProps<"button"> & { pending?: boolean }) {
  return (
    <button
      type={type}
      {...props}
      className="action"
      disabled={pending || disabled}
      aria-busy={pending}
    >
      {pending ? <Spinner /> : children}
    </button>
  );
}

type PageState = "ready" | "loading" | "end";
export function LoadMore({
  state,
  onLoad,
}: {
  state: PageState;
  onLoad: () => void;
}) {
  if (state === "end")
    return (
      <p role="status" className="text-muted">
        {copy.end}
      </p>
    );
  return (
    <button
      type="button"
      className="inline-flex min-h-target items-center text-link underline disabled:text-muted"
      disabled={state === "loading"}
      onClick={onLoad}
    >
      {state === "loading" ? <Spinner /> : copy.more}
    </button>
  );
}
