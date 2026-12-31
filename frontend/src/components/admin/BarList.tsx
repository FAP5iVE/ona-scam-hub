import type { Analytics } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";
import { measures } from "./SummaryCards";
import styles from "./BarList.module.css";

export function BarList({ summary }: { summary: Analytics }) {
  const scale = Math.max(1, ...measures.map((measure) => summary[measure]));
  return (
    <section className="grid gap-3">
      <h2>{adminCopy.bars}</h2>
      <ul className="grid gap-3">
        {measures.map((measure) => (
          <li key={measure} className="grid gap-1">
            <div className="flex justify-between gap-2">
              <span>{adminCopy[measure]}</span>
              <span className="font-semibold">{summary[measure]}</span>
            </div>
            <meter
              min={0}
              max={scale}
              value={summary[measure]}
              aria-hidden="true"
              className={styles["meter"]}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}
