// Demo backend: fixtures only, no network, no files. Used by the site demo, `npm run dev` and screenshots.
import type { Api, AppState, Result, EventKind } from './api';
import { on as subscribe } from './events';
import fixture from '../demo/fixtures/state.json';

const state = structuredClone(fixture) as unknown as AppState;
// ?signedout shows the sign-in screens in the demo.
if (new URLSearchParams(location.search).has('signedout')) state.account = null;

export function createDemoApi(): Api {
  return {
    mode: 'demo',
    async call<T>(command: string, args: unknown[] = []): Promise<Result<T>> {
      // Demo replies are always successful; the write path is simulated, nothing is saved anywhere.
      console.info('[demo]', command, args);
      return { ok: true, data: undefined as T };
    },
    async state() {
      return structuredClone(state);
    },
    on: subscribe as (kind: EventKind, handler: (payload: any) => void) => () => void,
  };
}
