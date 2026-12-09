import { createHash, randomUUID } from "node:crypto";

const base = process.env.SPLITSYNC_TEST_URL ?? "http://127.0.0.1:8787";
if (!new URL(base).hostname.match(/^(localhost|127\.0\.0\.1)$/)) throw new Error("Smoke test only runs against localhost");

async function call(path, method = "GET", body, token, extra = {}) {
  const headers = { ...extra };
  if (token) headers.authorization = `Bearer ${token}`;
  if (path.startsWith("/api/auth/")) headers.origin = base;
  if (body && !(body instanceof Uint8Array)) {
    headers["content-type"] = "application/json";
    body = JSON.stringify(body);
  }
  const response = await fetch(base + path, { method, headers, body });
  const type = response.headers.get("content-type") || "";
  const value = type.includes("application/json") ? await response.json() : new Uint8Array(await response.arrayBuffer());
  return { status: response.status, value };
}

function ok(result, status) {
  if (result.status !== status) throw new Error(`Expected ${status}, got ${result.status}: ${JSON.stringify(result.value)}`);
  return result.value;
}

const password = randomUUID() + randomUUID();
const ownerEmail = `smoke-${randomUUID()}@example.test`;
const friendEmail = `smoke-${randomUUID()}@example.test`;
for (const email of [ownerEmail, friendEmail]) ok(await call("/api/auth/signup", "POST", { email, password }), 201);
const owner = ok(await call("/api/client/login", "POST", { email: ownerEmail, password, deviceName: "smoke owner" }), 200).token;
const friend = ok(await call("/api/client/login", "POST", { email: friendEmail, password, deviceName: "smoke friend" }), 200).token;
const save = ok(await call("/api/client/saves", "POST", { gameId: "mario", label: "Smoke checkpoint" }, owner), 201).save.id;

async function upload(token, data, expected, status) {
  const checksum = createHash("sha256").update(data).digest("hex");
  return ok(await call(`/api/client/saves/${save}`, "PUT", data, token, {
    "x-expected-revision": String(expected), "x-sha256": checksum, "x-client-version": "smoke.1",
  }), status);
}

const first = new TextEncoder().encode("checkpoint one");
const second = new TextEncoder().encode("checkpoint two");
await upload(owner, first, 0, 200);
ok(await call(`/api/client/saves/${save}`, "GET", undefined, friend), 404);
await upload(owner, second, 1, 200);
const conflict = await upload(owner, first, 1, 409);
if (conflict.currentRevision !== 2) throw new Error("Wrong conflict revision");
const downloaded = ok(await call(`/api/client/saves/${save}?download=1`, "GET", undefined, owner), 200);
if (new TextDecoder().decode(downloaded) !== "checkpoint two") throw new Error("Downloaded save does not match");
const list = ok(await call("/api/client/saves", "GET", undefined, owner), 200).saves;
if (!list.some((entry) => entry.id === save)) throw new Error("Personal save missing from library");
ok(await call("/api/client/logout", "POST", {}, friend), 200);
ok(await call("/api/client/me", "GET", undefined, friend), 401);
console.log("Account, client token, personal save, ownership, conflict, download, and logout checks passed.");
