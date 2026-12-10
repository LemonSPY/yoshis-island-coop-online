// Sheet registry: every right-hand sheet, by name. Add a sheet = one file + one line here.
import type { Component } from 'svelte';
import Host from './host/Host.svelte';
import Join from './join/Join.svelte';
import Controls from './controls/Controls.svelte';
import Settings from './settings/Settings.svelte';
import GameSetup from './setup/GameSetup.svelte';
import SendFile from './send-file/SendFile.svelte';
import Mods from './mods/Mods.svelte';
import Found from './found/Found.svelte';

export const sheets: Record<string, Component<any>> = {
  host: Host, join: Join, controls: Controls, settings: Settings, setup: GameSetup, 'send-file': SendFile, mods: Mods, found: Found,
};

const titles: Record<string, string | ((ctx: any) => string)> = {
  host: 'Host co-op',
  join: 'Join a friend',
  controls: (g) => `Controls · ${g?.title ?? ''}`,
  settings: 'Settings',
  found: 'Your games folders',
  setup: (g) => (g ? `Game setup · ${g.title}` : 'Add a game'),
  'send-file': 'Send a file',
  mods: (g) => `Mods · ${g?.title ?? ''}`,
};

const subtitles: Record<string, (ctx: any) => string> = {
  found: () => 'Checked on this PC by file fingerprint · nothing uploaded',
  host: (g) => (g ? `${g.title} · room opens when you start · friends only` : ''),
  join: (g) => (g ? `${g.title} · type the room name your friend shared` : ''),
};

export function sheetSubtitle(name: string, ctx: unknown): string {
  return subtitles[name]?.(ctx) ?? '';
}

export function sheetTitle(name: string, ctx: unknown): string {
  const t = titles[name];
  return typeof t === 'function' ? t(ctx) : t ?? name;
}

// Wider sheets for dense pages (settings has a category column).
const widths: Record<string, number> = { settings: 720, host: 470, controls: 470 };
export function sheetWidth(name: string): number {
  return widths[name] ?? 470;
}
