"use client";

import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { copy, pages } from "@/lib/copy";

export default function RouteError({ reset }: { reset: () => void }) {
  return (
    <div className="space-y-3">
      <Alert error>
        <h1 className="text-lead">{copy.error}</h1>
      </Alert>
      <Button onClick={reset}>{pages.retry}</Button>
    </div>
  );
}
