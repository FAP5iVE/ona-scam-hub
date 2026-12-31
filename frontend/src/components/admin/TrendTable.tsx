import type { Analytics } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";
import { measures } from "./SummaryCards";

export function TrendTable({ summary }: { summary: Analytics }) {
  return (
    <details>
      <summary className="flex min-h-target cursor-pointer items-center text-link underline">
        {adminCopy.tableLink}
      </summary>
      <table className="w-full text-secondary">
        <caption className="py-2 text-left">{adminCopy.totalCaption}</caption>
        <thead className="border-b border-border">
          <tr>
            <th scope="col" className="py-2 text-left">
              {adminCopy.measure}
            </th>
            <th scope="col" className="py-2 text-right">
              {adminCopy.count}
            </th>
          </tr>
        </thead>
        <tbody>
          {measures.map((measure) => (
            <tr key={measure} className="border-b border-rule">
              <th scope="row" className="py-2 text-left font-normal">
                {adminCopy[measure]}
              </th>
              <td className="py-2 text-right">{summary[measure]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
