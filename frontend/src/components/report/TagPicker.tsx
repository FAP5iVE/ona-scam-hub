import { reportCopy } from "@/lib/copy";
import { Tag } from "@/lib/schemas/common";
import type { z } from "zod";

export function TagPicker({
  tags,
  selected,
  onChange,
  error,
}: {
  tags: z.infer<typeof Tag>[];
  selected: string[];
  onChange: (items: string[]) => void;
  error?: string;
}) {
  return (
    <fieldset
      className="grid gap-1"
      aria-describedby={error ? "report-tag-error" : undefined}
    >
      <legend className="font-semibold">{reportCopy.tags}</legend>
      {tags.map((tag) => (
        <label key={tag.id} className="flex items-center gap-2">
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
        <p id="report-tag-error" className="text-risk">
          {error}
        </p>
      )}
    </fieldset>
  );
}
