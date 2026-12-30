import { MaskedIdentifier } from "@/lib/schemas/identifier";

export function MaskedValue({ masked }: { masked: string }) {
  if (!MaskedIdentifier.safeParse(masked).success) return null;
  return <bdi className="font-mono wrap-anywhere">{masked}</bdi>;
}
