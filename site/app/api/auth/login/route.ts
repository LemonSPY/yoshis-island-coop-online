import { createSession, database, equalHex, hashPassword, json, normalizeEmail, readJson, sameOrigin, sessionCookie } from "@/lib/auth";

type Account = { id: string; email: string; password_hash: string; salt: string };

export async function POST(request: Request) {
  if (!sameOrigin(request)) return json({ error: "Invalid request origin" }, 403);
  const body = await readJson(request);
  const email = normalizeEmail(body?.email);
  if (!email || typeof body?.password !== "string") return json({ error: "Invalid email or password." }, 401);
  const now = Math.floor(Date.now() / 1000);
  const key = `email:${email}`;
  const attempts = await database().prepare("SELECT failures, locked_until FROM login_attempts WHERE key = ?").bind(key).first<{ failures: number; locked_until: number }>();
  if (attempts && attempts.locked_until > now) return json({ error: "Too many attempts. Try again in 15 minutes." }, 429);
  const account = await database().prepare("SELECT id, email, password_hash, salt FROM users WHERE email = ?").bind(email).first<Account>();
  const check = await hashPassword(body.password, account?.salt ?? "00000000000000000000000000000000");
  if (!account || !equalHex(check, account.password_hash)) {
    const failures = (attempts?.failures ?? 0) + 1;
    await database().prepare("INSERT INTO login_attempts (key, failures, locked_until) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET failures = excluded.failures, locked_until = excluded.locked_until")
      .bind(key, failures >= 5 ? 0 : failures, failures >= 5 ? now + 900 : 0).run();
    return json({ error: "Invalid email or password." }, 401);
  }
  await database().prepare("DELETE FROM login_attempts WHERE key = ?").bind(key).run();
  const token = await createSession(account.id);
  return Response.json({ user: { id: account.id, email: account.email } }, { headers: { "set-cookie": sessionCookie(token, request), "cache-control": "no-store" } });
}
