import { pages } from './store';
import type { PageDef } from './types';

export function page(def: PageDef): PageDef {
  if (pages.some((p) => p.id === def.id)) throw new Error(`duplicate page ${def.id}`);
  pages.push(def);
  return def;
}

export function navPages(): PageDef[] {
  return pages.filter((p) => p.nav !== undefined).sort((a, b) => (a.nav ?? 0) - (b.nav ?? 0));
}

export function getPage(id: string): PageDef | undefined {
  return pages.find((p) => p.id === id);
}
