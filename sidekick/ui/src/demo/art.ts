// Placeholder art until the metadata providers supply real covers (docs/gui.md §5b). It is our own original
// painting (docs/launcher-redesign/source/art.png), colour-tinted per game exactly like the round-3 mockups.
// Never third-party art.
import island from '../assets/island.webp';
import islandSmall from '../assets/island-sm.webp';

export const ISLAND = island;
export const ISLAND_SMALL = islandSmall;

const hash = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

// The mockup tints (.h1–.h6), plus the untinted original for the flagship.
const TINTS = [
  'none',
  'hue-rotate(-50deg)',
  'hue-rotate(160deg) saturate(.7)',
  'hue-rotate(230deg) saturate(.6)',
  'hue-rotate(90deg) saturate(.8)',
  'hue-rotate(300deg) saturate(.7) brightness(.9)',
  'saturate(.35) brightness(.9)',
];

// A few framings so covers of the same painting don't all crop alike.
const FRAMES = ['70% 40%', '85% 35%', '55% 50%', '75% 60%', '62% 30%'];

/** Tint and framing for a game. Yoshi's Island (the flagship conversion) keeps the original colours. */
export function artFor(seed: string): { filter: string; position: string } {
  if (/island|yoshi/i.test(seed)) return { filter: 'none', position: '70% 40%' };
  const h = hash(seed);
  return { filter: TINTS[1 + (h % (TINTS.length - 1))], position: FRAMES[(h >>> 4) % FRAMES.length] };
}
