// Settings are declared once here. The Settings sheet builds its pages from this list, and each
// setting with a `command` is applied through the same Terminal command the terminal uses.
import { settings } from './store';
import type { SettingDef } from './types';

export function setting(def: SettingDef): SettingDef {
  if (settings.some((s) => s.key === def.key)) throw new Error(`duplicate setting ${def.key}`);
  settings.push(def);
  return def;
}

export const CATEGORIES: { id: SettingDef['category']; label: string }[] = [
  { id: 'account', label: 'Account' },
  { id: 'controls', label: 'Controls' },
  { id: 'online', label: 'Online' },
  { id: 'library', label: 'Library' },
  { id: 'saves', label: 'Saves & storage' },
  { id: 'appearance', label: 'Appearance' },
  { id: 'updates', label: 'Updates' },
  { id: 'help', label: 'Help' },
  { id: 'owner', label: 'Package owner' },
];
