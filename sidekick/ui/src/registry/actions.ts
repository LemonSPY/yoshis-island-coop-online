// Declare an action once. Place it with place() (see placements.ts). Pages never build buttons themselves.
import { actions } from './store';
import type { ActionDef } from './types';

export function action(def: ActionDef): ActionDef {
  if (actions.has(def.id)) throw new Error(`duplicate action ${def.id}`);
  actions.set(def.id, def);
  return def;
}

export function getAction(id: string): ActionDef | undefined {
  return actions.get(id);
}
