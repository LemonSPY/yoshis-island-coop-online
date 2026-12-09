import { apiRoute, clientUser, cloudSavesEnabled, database, json, readJson } from "@/lib/auth";

type Save = { id: string; owner_id: string; game_id: string; label: string; revision: number; updated_at: number };

export async function GET(request: Request) {
  return apiRoute(async () => {
  if (!cloudSavesEnabled()) return json({ error: "cloud_saves_not_ready" }, 503);
  const user = await clientUser(request);
  if (!user) return json({ error: "unauthorized" }, 401);
  const rows = await database().prepare("SELECT id, owner_id, game_id, label, revision, updated_at FROM saves WHERE owner_id = ? ORDER BY updated_at DESC LIMIT 100")
    .bind(user.id).all<Save>();
  return json({ saves: rows.results });
  });
}

export async function POST(request: Request) {
  return apiRoute(async () => {
  if (!cloudSavesEnabled()) return json({ error: "cloud_saves_not_ready" }, 503);
  const user = await clientUser(request);
  if (!user) return json({ error: "unauthorized" }, 401);
  const body = await readJson(request);
  const gameId = body?.gameId;
  const label = body?.label;
  if (typeof gameId !== "string" || !/^[a-z][a-z0-9-]{0,39}$/.test(gameId) || typeof label !== "string" || !label.trim() || label.length > 80) return json({ error: "invalid_save" }, 400);
  const id = crypto.randomUUID();
  const now = Math.floor(Date.now() / 1000);
  await database().prepare("INSERT INTO saves (id, owner_id, game_id, label, revision, updated_at) VALUES (?, ?, ?, ?, 0, ?)")
    .bind(id, user.id, gameId, label.trim(), now).run();
  return json({ save: { id, ownerId: user.id, gameId, label: label.trim(), revision: 0, updatedAt: now } }, 201);
  });
}
