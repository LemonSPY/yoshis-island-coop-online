// Helpers every action and screen uses: navigate, open sheets, toast, and call the backend.
import { api } from '../bridge';
import type { Result } from '../bridge/api';
import { route, sheet, toasts, app, type Toast } from './state';
import { get } from 'svelte/store';

let nextToast = 1;

export function navigate(page: string, extra: Partial<{ gameId: string; tab: string }> = {}): void {
  route.set({ page, ...extra });
  sheet.set(null);
}

export function openSheet(name: string, ctx?: unknown): void {
  sheet.set({ name, ctx });
}

export function closeSheet(): void {
  sheet.set(null);
}

export function currentRoute() {
  return get(route);
}

export function toast(text: string, tone: Toast['tone'] = 'info', action?: Toast['action'], ms = 5000): void {
  const id = nextToast++;
  toasts.update((list) => [...list.slice(-3), { id, text, tone, action }]);
  if (ms > 0) setTimeout(() => dismiss(id), ms);
}

export function dismiss(id: number): void {
  toasts.update((list) => list.filter((t) => t.id !== id));
}

/** Run a backend command. Shows a toast on failure and returns the result either way. */
export async function command<T = unknown>(name: string, args: unknown[] = [], quiet = false): Promise<Result<T>> {
  const result = await api.call<T>(name, args);
  if (!result.ok && !quiet) toast(result.error ?? 'That did not work.', 'bad');
  if (result.ok) void refresh();
  if (result.ok && result.message && !quiet) toast(result.message, 'good');
  return result;
}

/** Re-read the whole backend snapshot (after a command that changes account, files or games). */
export async function refresh(): Promise<void> {
  app.set(await api.state());
}
