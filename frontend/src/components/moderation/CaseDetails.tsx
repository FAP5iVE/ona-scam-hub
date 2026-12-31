import type { QueueClaim } from "@/lib/api/types";
import { moderationCopy } from "@/lib/copy";

const dateFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Blantyre",
  dateStyle: "medium",
  timeStyle: "short",
});

function fields(details: QueueClaim["details"]): [string, string][] {
  switch (details.kind) {
    case "report":
      return [
        [moderationCopy.fields.identifier, details.identifier_value],
        [moderationCopy.fields.identifierType, details.identifier_type],
        [moderationCopy.fields.channel, details.channel.replaceAll("_", " ")],
        [moderationCopy.fields.tags, details.tag_labels.join(", ")],
        [
          moderationCopy.fields.description,
          details.description ?? moderationCopy.notProvided,
        ],
        [
          moderationCopy.fields.brand,
          details.brand ?? moderationCopy.notProvided,
        ],
        [
          moderationCopy.fields.submitted,
          dateFormat.format(new Date(details.created_at)),
        ],
      ];
    case "appeal":
      return [
        [moderationCopy.fields.identifier, details.identifier_value],
        [moderationCopy.fields.identifierType, details.identifier_type],
        [
          moderationCopy.fields.priorStatus,
          details.prior_status.replaceAll("_", " "),
        ],
        [moderationCopy.fields.appealReason, details.reason],
        [
          moderationCopy.fields.submitted,
          dateFormat.format(new Date(details.created_at)),
        ],
      ];
    case "merchant_verification":
      return [
        [moderationCopy.fields.merchant, details.merchant_name],
        [moderationCopy.fields.profileSlug, details.merchant_slug],
        [moderationCopy.fields.verificationNote, details.note],
        [
          moderationCopy.fields.submitted,
          dateFormat.format(new Date(details.submitted_at)),
        ],
      ];
    case "review_comment":
      return [
        [moderationCopy.fields.merchant, details.merchant_name],
        [moderationCopy.fields.profileSlug, details.merchant_slug],
        [
          moderationCopy.fields.rating,
          moderationCopy.ratingOutOfFive(details.rating),
        ],
        [moderationCopy.fields.tags, details.tag_labels.join(", ")],
        [moderationCopy.fields.comment, details.comment],
        [
          moderationCopy.fields.submitted,
          dateFormat.format(new Date(details.created_at)),
        ],
      ];
  }
}

export function CaseDetails({ details }: { details: QueueClaim["details"] }) {
  return (
    <dl className="grid gap-3 rounded-control bg-surface p-3">
      {fields(details).map(([label, value]) => (
        <div key={label} className="grid gap-1 min-w-0">
          <dt className="text-secondary font-semibold">{label}</dt>
          <dd className="wrap-anywhere whitespace-pre-wrap">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
