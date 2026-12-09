import { apiRoute, createSession, database, hashPassword, json, normalizeEmail, PASSWORD_ITERATIONS, randomSalt, readJson, sameOrigin, sessionCookie, validPassword } from "@/lib/auth";

export async function POST(request: Request) {
  return apiRoute(async () => {
  if (!sameOrigin(request)) return json({ error: "invalid_origin" }, 403);
  const body = await readJson(request);
  const email = normalizeEmail(body?.email);
  if (!email || !validPassword(body?.password)) return json({ error: "invalid_signup", message: "Use a valid email and a password of 12–128 characters." }, 400);
  const existing = await database().prepare("SELECT id FROM users WHERE email = ?").bind(email).first();
  if (existing) return json({ error: "email_registered" }, 409);
  const id = crypto.randomUUID();
  const salt = randomSalt();
  const passwordHash = await hashPassword(body.password, salt);
  try {
    await database().prepare("INSERT INTO users (id, email, password_hash, salt, password_iterations, created_at) VALUES (?, ?, ?, ?, ?, ?)")
      .bind(id, email, passwordHash, salt, PASSWORD_ITERATIONS, Math.floor(Date.now() / 1000)).run();
  } catch (error) {
    if (String(error).includes("UNIQUE constraint failed")) return json({ error: "email_registered" }, 409);
    throw error;
  }
  const token = await createSession(id);
  return Response.json({ user: { id, email } }, { status: 201, headers: { "set-cookie": sessionCookie(token, request), "cache-control": "no-store" } });
  });
}
