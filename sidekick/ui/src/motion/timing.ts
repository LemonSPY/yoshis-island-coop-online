// Shared timings and the reduce-motion check (docs/gui.md §6). Every preset reads this at call time.
import { cubicOut } from 'svelte/easing';

export const T = {
  pageIn: 180,       // page_in: content fade + rise
  pageRise: 8,       // px
  stagger: 30,       // ms between cards
  staggerMax: 8,     // cards that cascade; the rest arrive with the 8th
  sheet: 240,        // sheet_in / sheet_out
  press: 90,         // press scale
  lift: 4,           // hover_lift px
  parallax: 6,       // art_parallax px (±)
  titleReveal: 400,  // title_reveal total
  titleLetter: 220,  // each letter's own fade
  shimmer: 1400,     // skeleton sweep loop
  progress: 300,     // progress bar tween
  toast: 180,        // toast slide
  toastHide: 5000,   // auto-hide
  pulse: 2000,       // live presence glow loop
  success: 360,      // check draw
  fade: 60,          // reduce-motion replacement
} as const;

export const easeOut = cubicOut;

/** True when the app's Reduce motion setting is on, or the OS asks for reduced motion. Read at call time. */
export function reduced(): boolean {
  if (typeof document === 'undefined') return false;
  if (document.documentElement.dataset.reduceMotion === 'true') return true;
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Delay for card index i in a cascade: 30 ms apart, capped at the 8th card. Zero under reduce motion. */
export function staggerDelay(index: number): number {
  if (reduced()) return 0;
  return Math.min(Math.max(index, 0), T.staggerMax - 1) * T.stagger;
}
