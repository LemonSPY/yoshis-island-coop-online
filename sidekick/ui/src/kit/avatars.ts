// Original generated avatars: each id has a colour pair (gradient from -> to) and a motif.
// Motifs are hand-drawn 100x100 SVG fragments filled with currentColor; add a new avatar by
// adding a motif here and an entry to AVATARS. Ids must match the ones used in fixtures and the setup screen.

export type MotifId = 'split' | 'crescent' | 'spark' | 'wave' | 'sun' | 'leaf';

export interface AvatarDef {
  from: string;
  to: string;
  motif: MotifId;
}

export const MOTIFS: Record<MotifId, string> = {
  // half filled, half open: a split circle
  split: '<path d="M50 0a50 50 0 0 0 0 100z" fill="currentColor"/><path d="M50 0a50 50 0 0 1 0 100" fill="none" stroke="currentColor" stroke-width="6"/>',
  crescent: '<path d="M62 17a36 36 0 1 0 21 53A30 30 0 0 1 62 17z" fill="currentColor"/>',
  spark: '<path d="M50 18C54 40 60 46 82 50 60 54 54 60 50 82 46 60 40 54 18 50 40 46 46 40 50 18z" fill="currentColor"/>',
  wave: '<path d="M0 60C16 46 30 46 45 60S74 74 90 60 100 52 100 52V100H0z" fill="currentColor"/><path d="M0 78C16 64 30 64 45 78S74 92 90 78 100 70 100 70" fill="none" stroke="currentColor" stroke-width="5"/>',
  sun: '<circle cx="50" cy="50" r="17" fill="currentColor"/><g fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round"><path d="M50 13v10M50 77v10M13 50h10M77 50h10M24.7 24.7l7 7M68.3 68.3l7 7M75.3 24.7l-7 7M31.7 68.3l-7 7"/></g>',
  leaf: '<path d="M18 82C18 42 38 20 84 16 86 62 64 84 18 82z" fill="currentColor"/>',
};

export const AVATARS: Record<string, AvatarDef> = {
  'mint-spark': { from: '#7be0a0', to: '#1f6b4a', motif: 'spark' },
  'coral-moon': { from: '#ff8a7a', to: '#7a2f2a', motif: 'crescent' },
  'blue-wave': { from: '#7fb3ff', to: '#24407a', motif: 'wave' },
  'amber-sun': { from: '#f5c063', to: '#7a5a1c', motif: 'sun' },
  'violet-star': { from: '#b9a2ff', to: '#3b2a7a', motif: 'split' },
  'teal-leaf': { from: '#5fd6d0', to: '#1d5b59', motif: 'leaf' },
};

export const FALLBACK_AVATAR = 'mint-spark';

// Returns the avatar definition for an id, or undefined so the caller can fall back to an initial.
export function avatarDef(id: string | undefined): AvatarDef | undefined {
  return id ? AVATARS[id] : undefined;
}

// Inline SVG markup for an avatar's motif, sized to fill its box. Input is only static strings above.
export function motifSvg(motif: MotifId): string {
  return `<svg viewBox="0 0 100 100" width="100%" height="100%" aria-hidden="true">${MOTIFS[motif]}</svg>`;
}

// A generated avatar as a PNG data URL, for uploading to the account. Square: every screen clips it to a circle.
export async function avatarPng(id: string, size = 256): Promise<string> {
  const def = AVATARS[id] ?? AVATARS[FALLBACK_AVATAR];
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 100 100">`
    + `<defs><linearGradient id="g" x1="0.18" y1="0.12" x2="0.82" y2="0.88"><stop offset="0" stop-color="${def.from}"/>`
    + `<stop offset="1" stop-color="${def.to}"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/>`
    + `<g transform="translate(19 19) scale(0.62)" color="#fffdf6" opacity="0.92">${MOTIFS[def.motif]}</g></svg>`;
  const image = new Image();
  image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  canvas.getContext('2d')!.drawImage(image, 0, 0, size, size);
  return canvas.toDataURL('image/png');
}
