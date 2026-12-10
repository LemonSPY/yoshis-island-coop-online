// Original placeholder art, generated per seed (never third-party covers). Layered gradients, an arch-and-hills motif
// drawn here, and a grain overlay. The same seed always gives the same picture.
const hash = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7);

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
    + `<path d='M70 500V300Q70 170 200 170Q330 170 330 300V500Z' fill='hsl(${h2} 60% 88% / .14)'/>`
    + `<path d='M120 500V330Q120 250 200 250Q280 250 280 330V500Z' fill='hsl(${h1} 60% 92% / .10)'/>`
    + `<circle cx='200' cy='120' r='46' fill='hsl(${h3} 90% 80% / .22)'/>`
    + `<path d='M0 400Q90 350 170 385T400 370V500H0Z' fill='hsl(${h1} 55% 6% / .6)'/>`
    + `</svg>`;
  return { background, motif: `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}")` };
}

// Film grain, shared by every cover (fractal noise, original).
export const GRAIN = `url("data:image/svg+xml;utf8,${encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)' opacity='.5'/></svg>")}")`;
