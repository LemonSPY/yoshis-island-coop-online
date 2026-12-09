import { randomUUID } from "node:crypto";

const base = process.env.SPLITSYNC_TEST_URL;
if (!base || new URL(base).protocol !== "https:") {
  throw new Error("Set SPLITSYNC_TEST_URL to the deployed HTTPS Site URL.");
}

async function call(path, method = "GET", body, token, browser = false, cookie) {
  const headers = { accept: "application/json" };
  if (token) headers.authorization = `Bearer ${token}`;
  if (browser) headers.origin = base;
  if (cookie) headers.cookie = cookie;
  if (body) headers["content-type"] = "application/json";
  const response = await fetch(base + path, {
    method, headers, body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(15000),
  });
  const result = await response.json();
  if (!result || typeof result !== "object") throw new Error(`${path}: non-JSON response`);
  return { status: response.status, result, cookie: response.headers.get("set-cookie")?.split(";")[0] };
}

function expect(actual, status, code) {
  if (actual.status !== status || (code && actual.result.error !== code)) {
    throw new Error(`Expected ${status}${code ? ` ${code}` : ""}; got ${actual.status} ${JSON.stringify(actual.result)}`);
  }
  return actual.result;
}

const email = `smoke-${randomUUID()}@example.test`;
const password = randomUUID() + randomUUID();
expect(await call("/api/auth/signup", "POST", { email, password }, undefined, true), 201);
const browserLogin = await call("/api/auth/login", "POST", { email, password }, undefined, true);
expect(browserLogin, 200);
if (!browserLogin.cookie?.startsWith("splitsync_session=")) throw new Error("Browser login did not set a session cookie");
if (expect(await call("/api/me", "GET", undefined, undefined, false, browserLogin.cookie), 200).user?.email !== email) {
  throw new Error("Browser session did not resolve to the created account");
}
expect(await call("/api/auth/logout", "POST", undefined, undefined, true, browserLogin.cookie), 200);
expect(await call("/api/me", "GET", undefined, undefined, false, browserLogin.cookie), 401, "unauthorized");
const { token, expiresAt, user } = expect(await call("/api/client/login", "POST", { email, password, deviceName: "deployed smoke" }), 200);
if (!/^[0-9a-f]{64}$/.test(token) || typeof expiresAt !== "number" || user?.email !== email) {
  throw new Error("Login response does not match the client contract");
}
if (expect(await call("/api/client/me", "GET", undefined, token), 200).user?.id !== user.id) {
  throw new Error("Bearer token did not resolve to the created account");
}
expect(await call("/api/client/saves", "GET", undefined, token), 503, "cloud_saves_not_ready");
expect(await call("/api/client/logout", "POST", undefined, token), 200);
expect(await call("/api/client/me", "GET", undefined, token), 401, "unauthorized");
expect(await call("/api/client/login", "POST", { email: "bad", password }), 401, "invalid_credentials");
expect(await call("/api/client/login", "POST", { email: `unknown-${randomUUID()}@example.test`, password }), 401, "invalid_credentials");
console.log("Deployed signup, browser login/session/logout, client login/bearer/logout, JSON errors, and disabled cloud saves passed.");
