import "server-only";
import { z } from "zod";
import { fetchApi, requestId } from "./server";

const deployedHealth = z.strictObject({
  status: z.literal("ok"),
  database: z.enum(["up", "down"]),
  migration_version: z.int().positive().nullable(),
});

export async function readApiHealth(incoming: Headers) {
  try {
    const upstream = await fetchApi("/health", {
      requestId: requestId(incoming),
    });
    if (!upstream.ok) return null;
    return deployedHealth.parse(await upstream.json());
  } catch {
    return null;
  }
}
