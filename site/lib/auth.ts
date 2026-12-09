import { env } from "cloudflare:workers";
import { cookies } from "next/headers";

const COOKIE = "splitsync_session";
const SESSION_SECONDS = 60 * 60 * 24 * 7;
export const PASSWORD_ITERATIONS = 100_000;
const encoder = new TextEncoder();

export type User = { id: string; email: string };

export function database() {
  if (!env.DB) throw new Error("SplitSync account database is unavailable");
  return env.DB;
}

export function cloudSavesEnabled(): boolean {
  return (env as unknown as { SPLITSYNC_CLOUD_ENABLED?: string }).SPLITSYNC_CLOUD_ENABLED === "true";
}

export function normalizeEmail(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const email = value.trim().toLowerCase();
  return email.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? email : null;
}

export function validPassword(value: unknown): value is string {
  return typeof value === "string" && value.length >= 12 && value.length <= 128;
}

function hex(bytes: Uint8Array): string {
  return [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function sha256(value: string): Promise<string> {
  return hex(new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(value))));
}

export function randomToken(): string {
  return hex(crypto.getRandomValues(new Uint8Array(32)));
}

export function randomSalt(): string {
  return hex(crypto.getRandomValues(new Uint8Array(16)));
}

export async function hashPassword(password: string, salt: string, iterations = PASSWORD_ITERATIONS): Promise<string> {
  if (!Number.isInteger(iterations) || iterations < 1 || iterations > PASSWORD_ITERATIONS) {
    throw new Error("Unsupported password hash iteration count");
  }
  const key = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: encoder.encode(salt), iterations }, key, 256);
  return hex(new Uint8Array(bits));
}

export function equalHex(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let difference = 0;
  for (let index = 0; index < a.length; index++) difference |= a.charCodeAt(index) ^ b.charCodeAt(index);
  return difference === 0;
}

export function sameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  return !!origin && origin === new URL(request.url).origin;
}

export function json(data: object, status = 200): Response {
  return Response.json(data, { status, headers: { "cache-control": "no-store" } });
}

export async function apiRoute(run: () => Promise<Response>): Promise<Response> {
  try {
    return await run();
  } catch (error) {
    console.error("SplitSync API failure", error);
    return json({ error: "internal_error" }, 500);
  }
}

export async function readJson(request: Request): Promise<Record<string, unknown> | null> {
  if (Number(request.headers.get("content-length") || 0) > 4096) return null;
  try {
    const value = await request.json();
    return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : null;
  } catch { return null; }
}

export async function createSession(userId: string): Promise<string> {
  const token = randomToken();
  await database().prepare("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)")
    .bind(await sha256(token), userId, Math.floor(Date.now() / 1000) + SESSION_SECONDS).run();
  return token;
}

export function sessionCookie(token: string, request: Request): string {
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `${COOKIE}=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=${SESSION_SECONDS}${secure}`;
}

export function clearSessionCookie(request: Request): string {
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `${COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0${secure}`;
}

export async function currentUser(): Promise<User | null> {
  const cookie = (await cookies()).get(COOKIE)?.value;
  if (!cookie || !/^[0-9a-f]{64}$/.test(cookie)) return null;
  const row = await database().prepare("SELECT users.id, users.email FROM sessions JOIN users ON users.id = sessions.user_id WHERE token_hash = ? AND expires_at > ?")
    .bind(await sha256(cookie), Math.floor(Date.now() / 1000)).first<User>();
  return row ?? null;
}

export async function clientUser(request: Request): Promise<User | null> {
  const match = request.headers.get("authorization")?.match(/^Bearer ([0-9a-f]{64})$/);
  if (!match) return null;
  return await database().prepare("SELECT users.id, users.email FROM device_tokens JOIN users ON users.id = device_tokens.user_id WHERE token_hash = ? AND expires_at > ?")
    .bind(await sha256(match[1]), Math.floor(Date.now() / 1000)).first<User>();
}
