// Shell stores: where the user is, which sheet is open, toasts, and the latest backend state.
import { writable } from 'svelte/store';
import type { AppState } from '../bridge/api';

export interface Route { page: string; gameId?: string; tab?: string }
export interface SheetState { name: string; ctx?: any }
export interface Toast { id: number; text: string; tone: 'info' | 'good' | 'warn' | 'bad'; action?: { label: string; run: () => void } }

export const route = writable<Route>({ page: 'home' });
export const sheet = writable<SheetState | null>(null);
export const toasts = writable<Toast[]>([]);
export const app = writable<AppState | null>(null);
export const booting = writable(true);
