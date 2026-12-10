// The registry's storage: actions, slot placements, settings and pages. Pure data; no UI imports.
import type { ActionDef, SettingDef, PageDef } from './types';

export const actions = new Map<string, ActionDef>();
export const placements = new Map<string, string[]>();   // slot -> action ids, in placement order
export const settings: SettingDef[] = [];
export const pages: PageDef[] = [];
