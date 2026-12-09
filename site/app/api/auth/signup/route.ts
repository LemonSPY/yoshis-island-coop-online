import { createSession, database, hashPassword, json, normalizeEmail, randomSalt, readJson, sameOrigin, sessionCookie, validPassword } from "@/lib/auth";

export async function POST(request: Request) {
  if (!sameOrigin(request)) return json({ error: "Invalid request origin" }, 403);
  const body = await readJson(request);
  const email = normalizeEmail(body?.email);
  if (!email || !validPassword(body?.password)) return json({ error: "Use a valid email and a password of 12–128 characters." }, 400);
  const existing = await database().prepare("SELECT id FROM users WHERE email = ?").bind(email).first();
  if (existing) return json({ error: "That email is already registered." }, 409);
  const id = crypto.randomUUID();
  const salt = randomSalt();
  const passwordHash = await hashPassword(body.password, salt);
  try {
    await database().prepare("INSERT INTO users (id, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)")
      .bind(id, email, passwordHash, salt, Math.floor(Date.now() / 1000)).run();
  } catch { return json({ error: "Unable to create account. Try again." }, 409); }
  const token = await createSession(id);
  return Response.json({ user: { id, email } }, { status: 201, headers: { "set-cookie": sessionCookie(token, request), "cache-control": "no-store" } });
}
