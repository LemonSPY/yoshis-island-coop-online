// Slots are named spots pages render (game.primary, game.links, host.options, ...).
// Rules (docs/gui.md §3): one primary per slot, at most 3 inline, the rest go to `<slot>.more` (the ⋯ menu).
import { actions, placements } from './store';
import type { ActionDef } from './types';

export const INLINE_MAX = 3;

/** Declare one or more slots an action appears in. Order = placement order. */
export function place(id: string, ...slots: string[]): void {
  for (const slot of slots) {
    const list = placements.get(slot) ?? [];
    if (!list.includes(id)) list.push(id);
    placements.set(slot, list);
  }
}

export interface ResolvedSlot {
  primary?: ActionDef;
  inline: ActionDef[];
  more: ActionDef[];
}

function visibleIn(slot: string): ActionDef[] {
  return (placements.get(slot) ?? [])
    .map((id) => actions.get(id))
    .filter((d): d is ActionDef => !!d && !d.hidden);
}

/** Resolve a slot for rendering. A second primary is demoted to a normal action (warned in dev). */
export function resolve(slot: string): ResolvedSlot {
  let primary: ActionDef | undefined;
  const rest: ActionDef[] = [];
  for (const def of visibleIn(slot)) {
    if (def.primary && !primary) primary = def;
    else {
      if (def.primary) console.warn(`slot ${slot}: second primary ${def.id} demoted`);
      rest.push(def);
    }
  }
  const room = primary ? INLINE_MAX - 1 : INLINE_MAX;
  const extra = [...rest.slice(room), ...visibleIn(`${slot}.more`)];
  const seen = new Set<string>();
  const more = extra.filter((d) => (seen.has(d.id) ? false : (seen.add(d.id), true)));
  return { primary, inline: rest.slice(0, room), more };
}
