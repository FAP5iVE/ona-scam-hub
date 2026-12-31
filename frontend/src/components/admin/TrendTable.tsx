import type { Analytics } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";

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
              {adminCopy.trendDate}
            </th>
            <th scope="col" className="py-2 text-right">
              {adminCopy.trendReports}
            </th>
            <th scope="col" className="py-2 text-right">
              {adminCopy.trendHighRisk}
            </th>
          </tr>
        </thead>
        <tbody>
          {summary.trend.map((day) => (
            <tr key={day.date} className="border-b border-rule">
              <th scope="row" className="py-2 text-left font-normal">
                <time dateTime={day.date}>{day.date}</time>
              </th>
              <td className="py-2 text-right">{day.reports}</td>
              <td className="py-2 text-right">{day.high_risk}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
