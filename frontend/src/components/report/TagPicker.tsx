import { reportCopy } from "@/lib/copy";
import { Tag } from "@/lib/schemas/common";
import type { z } from "zod";

export function TagPicker({
  tags,
  selected,
  onChange,
  error,
  legend = reportCopy.tags,
  errorId = "report-tag-error",
  disabled = false,
}: {
  tags: z.infer<typeof Tag>[];
  selected: string[];
  onChange: (items: string[]) => void;
  error?: string;
  legend?: string;
  errorId?: string;
  disabled?: boolean;
}) {
  return (
    <fieldset
      className="grid gap-1"
      disabled={disabled}
      aria-describedby={error ? errorId : undefined}
    >
      <legend className="font-semibold">{legend}</legend>
      {tags.map((tag) => (
        <label key={tag.id} className="flex min-h-target items-center gap-2">
          <input
            type="checkbox"
            checked={selected.includes(tag.id)}
            onChange={(event) =>
              onChange(
                event.target.checked
                  ? [...selected, tag.id]
                  : selected.filter((id) => id !== tag.id),
              )
            }
          />
          {tag.label}
        </label>
      ))}
      {error && (
        <p id={errorId} className="text-risk">
          {error}
        </p>
      )}
    </fieldset>
  );
}
