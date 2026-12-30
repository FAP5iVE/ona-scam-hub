import { copy } from "@/lib/copy";

export function CarrierBadge({ carrier }: { carrier: string | null }) {
  if (!carrier?.trim()) return null;
  return (
    <span className="text-secondary text-muted wrap-anywhere">
      {copy.possibleCarrier}: {carrier}
    </span>
  );
}
