import type { AuditEvent } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";

const timestamp = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Africa/Blantyre",
});

function knownLabel(labels: Readonly<Record<string, string>>, value: string) {
  return Object.hasOwn(labels, value) ? labels[value] : adminCopy.notRecorded;
}

export function AuditTable({ events }: { events: AuditEvent[] }) {
  return (
    <div
      role="region"
      aria-label={adminCopy.auditRegion}
      tabIndex={0}
      className="min-w-0 overflow-x-auto border border-border bg-surface"
    >
      <table className="min-w-max text-secondary">
        <caption className="p-2 text-left">{adminCopy.auditCaption}</caption>
        <thead>
          <tr className="border-b border-border">
            {[
              adminCopy.auditId,
              adminCopy.occurred,
              adminCopy.actor,
              adminCopy.action,
              adminCopy.targetType,
              adminCopy.targetId,
              adminCopy.requestId,
            ].map((column) => (
              <th className="px-3 py-2 text-left" key={column} scope="col">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {events.map((entry) => (
            <tr className="border-b border-rule" key={entry.id}>
              <th scope="row" className="px-3 py-2 text-left font-normal">
                {entry.id}
              </th>
              <td className="px-3 py-2">
                <time dateTime={entry.occurred_at}>
                  {timestamp.format(new Date(entry.occurred_at))}
                </time>
              </td>
              <td className="px-3 py-2">
                {entry.actor_id ?? adminCopy.notRecorded}
              </td>
              <td className="px-3 py-2">
                {knownLabel(adminCopy.actions, entry.action)}
              </td>
              <td className="px-3 py-2">
                {knownLabel(adminCopy.targets, entry.target_type)}
              </td>
              <td className="px-3 py-2">{entry.target_id}</td>
              <td className="px-3 py-2">
                {entry.request_id && /^[\w-]{1,64}$/.test(entry.request_id)
                  ? entry.request_id
                  : adminCopy.notRecorded}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
