"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Actions";
import { FormField, Input } from "@/components/ui/Fields";
import { merchantPublicCopy } from "@/lib/copy";

export function CopyProfileLink({ slug }: { slug: string }) {
  const [outcome, setOutcome] = useState<"copied" | "failed" | null>(null);
  const [link, setLink] = useState("");
  async function copy() {
    const url = window.location.origin + "/m/" + slug;
    setLink(url);
    try {
      await navigator.clipboard.writeText(url);
      setOutcome("copied");
    } catch {
      setOutcome("failed");
    }
  }
  return (
    <div className="grid gap-2">
      <Button onClick={() => void copy()}>{merchantPublicCopy.copyLink}</Button>
      {outcome === "copied" && <p role="status">{merchantPublicCopy.copied}</p>}
      {outcome === "failed" && (
        <>
          <p role="alert">{merchantPublicCopy.copyFailed}</p>
          <FormField
            id="merchant-public-link"
            label={merchantPublicCopy.linkLabel}
          >
            {(attributes) => (
              <Input
                {...attributes}
                readOnly
                value={link}
                onFocus={(event) => event.target.select()}
              />
            )}
          </FormField>
        </>
      )}
    </div>
  );
}
