import { headers } from "next/headers";
import { readApiHealth } from "@/lib/api/health";
import { healthCopy } from "@/lib/copy";

export const maxDuration = 100;

export default async function HealthPage() {
  const health = await readApiHealth(await headers());
  return (
    <section className="grid gap-4">
      <h1>{healthCopy.title}</h1>
      <p role="status">
        {health?.database === "up" && health.migration_version !== null
          ? healthCopy.ready(health.migration_version)
          : healthCopy.unavailable}
      </p>
    </section>
  );
}
