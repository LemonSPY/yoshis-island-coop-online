// Original placeholder art, generated per seed (never third-party covers). Layered gradients, an arch-and-hills motif
// drawn here, and a grain overlay. The same seed always gives the same picture.
const hash = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

// Six original motifs so covers read as different games. Pick is seeded per game.
type Motif = (h: number, a: number, b: number, c: number) => string;
const ground = (a: number) => `<path d='M0 400Q90 350 170 385T400 370V500H0Z' fill='hsl(${a} 55% 6% / .6)'/>`;
const MOTIFS: Motif[] = [
  (h, a, b, c) => `<path d='M70 500V300Q70 170 200 170Q330 170 330 300V500Z' fill='hsl(${b} 60% 88% / .14)'/>`   // gateway
    + `<path d='M120 500V330Q120 250 200 250Q280 250 280 330V500Z' fill='hsl(${a} 60% 92% / .10)'/>`
    + `<circle cx='200' cy='120' r='46' fill='hsl(${c} 90% 80% / .22)'/>` + ground(a),
  (h, a, b, c) => `<path d='M-20 500L120 210L210 360L290 160L430 500Z' fill='hsl(${b} 50% 80% / .16)'/>`   // peaks
    + `<path d='M290 160L320 225L270 230Z' fill='hsl(${c} 30% 98% / .35)'/>`
    + `<circle cx='${90 + h % 220}' cy='90' r='30' fill='hsl(${c} 95% 78% / .3)'/>` + ground(a),
  (h, a, b, c) => [0, 1, 2, 3, 4].map(i => `<rect x='${40 + i * 70}' y='${180 + ((h >> i) % 5) * 40}' width='44'`   // towers
    + ` height='400' rx='6' fill='hsl(${i % 2 ? b : c} 55% ${70 + i * 4}% / .16)'/>`).join('')
    + `<rect x='0' y='170' width='400' height='3' fill='hsl(${c} 90% 75% / .25)'/>`,
  (h, a, b, c) => `<circle cx='250' cy='170' r='110' fill='hsl(${b} 60% 70% / .2)'/>`   // planet
    + `<ellipse cx='250' cy='170' rx='170' ry='26' fill='none' stroke='hsl(${c} 90% 80% / .3)' stroke-width='5'/>`
    + Array.from({ length: 18 }, (_, i) => `<circle cx='${(h * (i + 3) * 37) % 400}' cy='${(h * (i + 7) * 53) % 500}' r='${1 + i % 3}' fill='white' opacity='.5'/>`).join(''),
  (h, a, b, c) => [0, 1, 2, 3].map(i => `<path d='M0 ${260 + i * 60}Q100 ${220 + i * 60} 200 ${260 + i * 60}T400 ${260 + i * 60}V500H0Z'`   // waves
    + ` fill='hsl(${i % 2 ? b : a} 60% ${60 - i * 10}% / .22)'/>`).join('')
    + `<circle cx='300' cy='130' r='40' fill='hsl(${c} 95% 80% / .3)'/>`,
  (h, a, b, c) => [0, 1, 2, 3, 4, 5].map(i => `<rect x='${-200 + i * 110}' y='-50' width='46' height='700'`   // speed lines
    + ` transform='rotate(24 200 250)' fill='hsl(${i % 2 ? c : b} 80% 75% / ${0.08 + (i % 3) * 0.05})'/>`).join('')
    + `<circle cx='200' cy='300' r='70' fill='none' stroke='hsl(${c} 90% 85% / .35)' stroke-width='10'/>`,
];

export function artFor(seed: string): { background: string; motif: string } {
  const h = hash(seed);
  const h1 = h % 360;
  const h2 = (h1 + 70 + (h >> 9) % 80) % 360;
  const h3 = (h1 + 180) % 360;
  const cx = 30 + (h >> 3) % 40;
  const background = [
    `radial-gradient(circle at ${cx}% 18%, hsl(${h1} 85% 62% / .55), transparent 48%)`,
    `radial-gradient(circle at 82% 84%, hsl(${h2} 70% 46% / .6), transparent 55%)`,
    `radial-gradient(ellipse at 65% 35%, hsl(${h3} 90% 72% / .22), transparent 42%)`,
    `linear-gradient(168deg, hsl(${h1} 42% 30%), hsl(${h2} 45% 9%))`,
  ].join(', ');
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 500' preserveAspectRatio='xMidYMid slice'>`
    + MOTIFS[(h >>> 5) % MOTIFS.length](h, h1, h2, h3) + `</svg>`;
  return { background, motif: `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}")` };
}

// Film grain, shared by every cover (fractal noise, original).
export const GRAIN = `url("data:image/svg+xml;utf8,${encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)' opacity='.5'/></svg>")}")`;
