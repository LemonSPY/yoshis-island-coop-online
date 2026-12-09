import { randomUUID } from "node:crypto";

const base = process.env.SPLITSYNC_TEST_URL ?? "http://127.0.0.1:8787";
if (!/^(localhost|127\.0\.0\.1)$/.test(new URL(base).hostname)) throw new Error("Smoke test only runs against localhost");

async function call(path, method = "GET", body, token, origin = false) {
  const headers = {};
  if (token) headers.authorization = `Bearer ${token}`;
  if (origin) headers.origin = base;
  if (body) { headers["content-type"] = "application/json"; body = JSON.stringify(body); }
  const response = await fetch(base + path, { method, body, headers });
  return { status: response.status, data: await response.json() };
}

function expect(result, status) {
  if (result.status !== status) throw new Error(`Expected ${status}; got ${result.status}: ${JSON.stringify(result.data)}`);
  return result.data;
}

const email = `smoke-${randomUUID()}@example.test`;
const password = randomUUID() + randomUUID();
expect(await call("/api/auth/signup", "POST", { email, password }, undefined, true), 201);
const client = expect(await call("/api/client/login", "POST", { email, password, deviceName: "local smoke" }), 200);
if (expect(await call("/api/client/me", "GET", undefined, client.token), 200).user.email !== email) throw new Error("Client account mismatch");
if (expect(await call("/api/client/saves", "GET", undefined, client.token), 503).error !== "cloud_saves_not_ready") throw new Error("Cloud gate missing");
expect(await call("/api/client/logout", "POST", {}, client.token), 200);
expect(await call("/api/client/me", "GET", undefined, client.token), 401);
console.log("Browser signup, native login, account lookup, disabled cloud saves, and token revocation passed.");
