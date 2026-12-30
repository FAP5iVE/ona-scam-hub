import { readApiHealth } from "@/lib/api/health";

export const maxDuration = 100;

export async function GET(request: Request) {
  const health = await readApiHealth(request.headers);
  const ready = health?.database === "up" && health.migration_version !== null;
  return Response.json(health ?? { status: "unavailable" }, {
    status: ready ? 200 : 503,
    headers: { "Cache-Control": "no-store" },
  });
}
