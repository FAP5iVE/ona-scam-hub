import { expect, test } from "@playwright/test";
import lookup from "../../contracts/fixtures/lookup/success.json";

test("the production proxy accepts only the server's runtime site origin", async ({
  request,
  baseURL,
}) => {
  const endpoint = "/api/proxy/lookup";
  const data = { type: "website", value: "example.test" };
  const response = await request.post(endpoint, {
    headers: {
      Origin: new URL(baseURL!).origin,
      "X-Request-ID": "runtime-origin",
    },
    data,
  });
  expect(response.status()).toBe(lookup.status);
  expect(response.headers()["x-request-id"]).toBe("runtime-origin");
  expect(await response.json()).toEqual(lookup.body);

  const foreign = await request.post(endpoint, {
    headers: { Origin: "http://127.0.0.1:3421" },
    data,
  });
  expect(foreign.status()).toBe(403);
});
