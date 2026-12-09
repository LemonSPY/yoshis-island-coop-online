import { env } from "cloudflare:workers";
import { apiRoute, clientUser, cloudSavesEnabled, database, json } from "@/lib/auth";

const MAX_BYTES = 8 * 1024 * 1024;
type Save = { id: string; owner_id: string; game_id: string; label: string; revision: number; updated_at: number };
type Revision = { id: string; object_key: string; checksum: string; size: number; client_version: string; created_at: number; revision: number };
type Context = { params: Promise<{ id: string }> };

async function visibleSave(id: string, userId: string): Promise<Save | null> {
  return await database().prepare("SELECT id, owner_id, game_id, label, revision, updated_at FROM saves WHERE id = ? AND owner_id = ?")
    .bind(id, userId).first<Save>();
}

function bucket() {
  if (!env.BUCKET) throw new Error("SplitSync save storage is unavailable");
  return env.BUCKET;
}

async function cappedBody(request: Request): Promise<Uint8Array | null> {
  if (Number(request.headers.get("content-length") || 0) > MAX_BYTES) return null;
  const reader = request.body?.getReader();
  if (!reader) return null;
  const parts: Uint8Array[] = [];
  let length = 0;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    length += value.length;
    if (length > MAX_BYTES) { await reader.cancel(); return null; }
    parts.push(value);
  }
  const data = new Uint8Array(length);
  let offset = 0;
  for (const part of parts) { data.set(part, offset); offset += part.length; }
  return data;
}

async function checksum(data: Uint8Array): Promise<string> {
  const bytes = new Uint8Array(data.length);
  bytes.set(data);
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes.buffer));
  return [...digest].map((value) => value.toString(16).padStart(2, "0")).join("");
}

export async function GET(request: Request, context: Context) {
  return apiRoute(async () => {
  if (!cloudSavesEnabled()) return json({ error: "cloud_saves_not_ready" }, 503);
  const user = await clientUser(request);
  if (!user) return json({ error: "unauthorized" }, 401);
  const { id } = await context.params;
  const save = await visibleSave(id, user.id);
  if (!save) return json({ error: "not_found" }, 404);
  const url = new URL(request.url);
  if (url.searchParams.get("download") !== "1") return json({ save });
  const requested = url.searchParams.get("revision");
  const revisionNumber = requested === null ? save.revision : Number(requested);
  if (!Number.isInteger(revisionNumber) || revisionNumber < 1) return json({ error: "invalid_revision" }, 400);
  const revision = await database().prepare("SELECT id, object_key, checksum, size, client_version, created_at, revision FROM save_revisions WHERE save_id = ? AND revision = ?")
    .bind(id, revisionNumber).first<Revision>();
  if (!revision) return json({ error: "not_found" }, 404);
  const object = await bucket().get(revision.object_key);
  if (!object) return json({ error: "missing_backup" }, 503);
  const bytes = new Uint8Array(await object.arrayBuffer());
  if (bytes.length !== revision.size || await checksum(bytes) !== revision.checksum) return json({ error: "damaged_backup" }, 503);
  return new Response(bytes, { headers: { "content-type": "application/octet-stream", "cache-control": "no-store", "x-save-revision": String(revision.revision), "x-sha256": revision.checksum } });
  });
}

export async function PUT(request: Request, context: Context) {
  return apiRoute(async () => {
  if (!cloudSavesEnabled()) return json({ error: "cloud_saves_not_ready" }, 503);
  const user = await clientUser(request);
  if (!user) return json({ error: "unauthorized" }, 401);
  const { id } = await context.params;
  const save = await visibleSave(id, user.id);
  if (!save) return json({ error: "not_found" }, 404);
  const expected = Number(request.headers.get("x-expected-revision"));
  const claimedChecksum = request.headers.get("x-sha256")?.toLowerCase();
  const clientVersion = request.headers.get("x-client-version") || "";
  if (!Number.isInteger(expected) || expected < 0 || !/^[0-9a-f]{64}$/.test(claimedChecksum || "") || !/^[A-Za-z0-9._-]{1,64}$/.test(clientVersion)) return json({ error: "invalid_headers" }, 400);
  if (save.revision !== expected) return json({ error: "revision_conflict", currentRevision: save.revision }, 409);
  const data = await cappedBody(request);
  if (!data || data.length === 0) return json({ error: "invalid_size", maxBytes: MAX_BYTES }, 413);
  const actual = await checksum(data);
  if (actual !== claimedChecksum) return json({ error: "checksum_mismatch" }, 400);
  const revision = expected + 1;
  const revisionId = crypto.randomUUID();
  const objectKey = `saves/${id}/${revisionId}`;
  await bucket().put(objectKey, data);
  const now = Math.floor(Date.now() / 1000);
  try {
    const result = await database().batch([
      database().prepare("INSERT INTO save_revisions (id, save_id, revision, object_key, checksum, size, client_version, created_at) SELECT ?, id, ?, ?, ?, ?, ?, ? FROM saves WHERE id = ? AND revision = ?")
        .bind(revisionId, revision, objectKey, actual, data.length, clientVersion, now, id, expected),
      database().prepare("UPDATE saves SET revision = ?, updated_at = ? WHERE id = ? AND revision = ?")
        .bind(revision, now, id, expected),
    ]);
    if (result[0].meta.changes !== 1 || result[1].meta.changes !== 1) {
      await bucket().delete(objectKey);
      const latest = await visibleSave(id, user.id);
      return json({ error: "revision_conflict", currentRevision: latest?.revision ?? null }, 409);
    }
  } catch {
    await bucket().delete(objectKey);
    return json({ error: "save_write_failed" }, 503);
  }
  return json({ saveId: id, revision, checksum: actual, size: data.length, updatedAt: now });
  });
}
