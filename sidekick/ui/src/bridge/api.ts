// The ONLY way the UI talks to Python. Two implementations: desktop.ts (QWebChannel, real backend)
// and demo.ts (fixtures, used by the site demo and by `npm run dev` without Python).
import type { Game, Friend, Room, Save, Transfer, LibraryFile, Settings, Account, Notice } from './types';

export interface Result<T = unknown> {
  ok: boolean;
  data?: T;
  /** Last line the backend reported on success (shown as a toast). */
  message?: string | null;
  /** Every line the backend reported during the call (for multi-line output such as `mods`). */
  lines?: string[];
  /** Human-readable reason shown in a toast when ok is false. */
  error?: string;
}

export interface Api {
  mode: 'desktop' | 'demo';
  /** Run a Terminal command, e.g. call('host', ['Room']). Returns structured JSON. */
  call<T = unknown>(command: string, args?: unknown[]): Promise<Result<T>>;
  /** Snapshot of everything the UI renders from. */
  state(): Promise<AppState>;
  /** Subscribe to events emitted by Python. Returns an unsubscribe function. */
  on(kind: EventKind, handler: (payload: any) => void): () => void;
}

export type EventKind = 'state' | 'auth_code' | 'notice' | 'game_changed' | 'room_updated' | 'update_available' | 'save_changed' | 'progress';

export interface AppState {
  version: string;
  account: Account | null;
  games: Game[];
  friends: Friend[];
  rooms: Room[];
  transfers: Transfer[];
  files: LibraryFile[];
  saves: Save[];
  settings: Settings;
  update: { available: boolean; required: boolean; latest: string | null };
  notices: Notice[];
  /** Desktop only: whether the OS gave the window a real blur (else the UI uses its opaque theme). */
  window?: { translucent: boolean };
  /** Games found by the folder scan that are not in the library yet (rom-scan). */
  found?: FoundGame[];
  /** A folder scan is running. */
  scanning?: boolean;
}

export interface FoundGame { path: string; folder: string; title: string; system: string; gameId?: string; needs?: string }
