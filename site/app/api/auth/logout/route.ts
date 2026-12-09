import { apiRoute, clearSessionCookie, database, json, sameOrigin, sha256 } from "@/lib/auth";

export async function POST(request: Request) {
  return apiRoute(async () => {
  if (!sameOrigin(request)) return json({ error: "invalid_origin" }, 403);
  const token = request.headers.get("cookie")?.match(/(?:^|;\s*)splitsync_session=([0-9a-f]{64})/)?.[1];
  if (token) await database().prepare("DELETE FROM sessions WHERE token_hash = ?").bind(await sha256(token)).run();
  return Response.json({ ok: true }, { headers: { "set-cookie": clearSessionCookie(request), "cache-control": "no-store" } });
  });
}
