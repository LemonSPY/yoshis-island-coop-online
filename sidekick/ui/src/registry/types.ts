// Declarations behind the "declare once, place anywhere" API (docs/gui.md §5).
export type Tone = 'primary' | 'normal' | 'quiet' | 'danger' | 'warn';

export interface ActionDef {
  id: string;
  label: string;
  icon?: string;
  /** Mint primary button. At most one per slot. */
  primary?: boolean;
  tone?: Tone;
  /** Runs the action. Receives the context object the slot was rendered with (e.g. a game). */
  run: (ctx?: any) => unknown;
  /** Evaluated per render. False disables the button and shows `reason`. */
  enabled?: (ctx?: any) => boolean;
  reason?: (ctx?: any) => string;
  /** 'planned' renders as "Coming soon" (disabled). `needs` is a SPLITSYNC_BACKLOG.md id. */
  status?: 'live' | 'planned';
  needs?: string;
  /** Hidden actions are declared but not shown anywhere. */
  hidden?: boolean;
}

export interface SettingDef {
  key: string;
  label: string;
  category: 'account' | 'controls' | 'online' | 'library' | 'saves' | 'appearance' | 'updates' | 'help' | 'owner';
  control: { type: 'toggle' } | { type: 'slider'; min: number; max: number; step?: number; unit?: string } | { type: 'choice'; options: string[] } | { type: 'text' } | { type: 'info' };
  default: unknown;
  hint?: string;
  /** Whether the value is per game (also shown in Game options). */
  scope?: 'global' | 'game';
  /** How the value reaches the backend: one Terminal command, e.g. ['delay', value]. */
  command?: (value: unknown) => [string, unknown[]] | null;
  status?: 'live' | 'planned';
  needs?: string;
  hidden?: boolean;
}

export interface PageDef {
  id: string;
  title: string;
  icon: string;
  /** Sidebar order. Undefined means the page is reached from elsewhere. */
  nav?: number;
  tabs?: string[];
  status?: 'live' | 'planned';
  needs?: string;
}
