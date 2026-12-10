// Svelte transitions for page_in, sheet_in/out, toast and icon_morph. Each falls back to a plain 60 ms fade under reduce motion.
import type { TransitionConfig } from 'svelte/transition';
import { T, easeOut, reduced } from './timing';

const fade = (delay = 0): TransitionConfig => ({ delay, duration: T.fade, easing: easeOut, css: (t) => `opacity: ${t}` });

/** page_in: content fades and rises 8 px in 180 ms. */
export function pageIn(_node: Element, { delay = 0 }: { delay?: number } = {}): TransitionConfig {
  if (reduced()) return fade(delay);
  return {
    delay, duration: T.pageIn, easing: easeOut,
    css: (t) => `opacity: ${t}; transform: translateY(${((1 - t) * T.pageRise).toFixed(2)}px)`,
  };
}

/** sheet_in / sheet_out: slides in from the right over 240 ms. The backdrop dim is the sheet's own job. */
export function sheetIn(_node: Element): TransitionConfig {
  if (reduced()) return fade();
  return { duration: T.sheet, easing: easeOut, css: (t) => `transform: translateX(${((1 - t) * 100).toFixed(2)}%)` };
}
export const sheetOut = sheetIn;

/** toast: slides up 12 px and fades. */
export function toastIn(_node: Element): TransitionConfig {
  if (reduced()) return fade();
  return { duration: T.toast, easing: easeOut, css: (t) => `opacity: ${t}; transform: translateY(${((1 - t) * 12).toFixed(2)}px)` };
}
export function toastOut(_node: Element): TransitionConfig {
  return reduced() ? fade() : { duration: T.toast, easing: easeOut, css: (t) => `opacity: ${t}` };
}

/** icon_morph: the new icon scales in place of the old one (play → spinner → check). */
export function iconMorph(_node: Element): TransitionConfig {
  if (reduced()) return fade();
  return { duration: T.toast, easing: easeOut, css: (t) => `opacity: ${t}; transform: scale(${(0.8 + 0.2 * t).toFixed(3)})` };
}
