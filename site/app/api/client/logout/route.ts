import { apiRoute, clientUser, database, json, sha256 } from "@/lib/auth";

export async function POST(request: Request) {
  return apiRoute(async () => {
  const user = await clientUser(request);
  if (!user) return json({ error: "unauthorized" }, 401);
  const token = request.headers.get("authorization")!.slice(7);
  await database().prepare("DELETE FROM device_tokens WHERE token_hash = ?").bind(await sha256(token)).run();
  return json({ ok: true });
  });
}
