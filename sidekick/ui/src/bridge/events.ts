// Tiny typed event hub. desktop.ts and demo.ts both publish into it so screens never care where data came from.
import type { EventKind } from './api';

type Handler = (payload: any) => void;
const handlers = new Map<EventKind, Set<Handler>>();

export function on(kind: EventKind, handler: Handler): () => void {
  if (!handlers.has(kind)) handlers.set(kind, new Set());
  handlers.get(kind)!.add(handler);
  return () => handlers.get(kind)?.delete(handler);
}

export function emit(kind: EventKind, payload: unknown): void {
  handlers.get(kind)?.forEach((handler) => {
    try {
      handler(payload);
    } catch (error) {
      console.error(`event ${kind} failed`, error);
    }
  });
}
