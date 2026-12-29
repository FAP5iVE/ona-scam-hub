import type { Tag } from "@/lib/api/types";

export function TagChip({ tag }: { tag: Tag }) {
  return (
    <span className="inline-block rounded-control border border-border bg-surface px-2 py-1 text-secondary text-text wrap-anywhere">
      {tag.label}
    </span>
  );
}
