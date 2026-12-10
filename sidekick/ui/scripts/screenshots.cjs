// Screenshots of every screen in demo mode at 1600x1000 (docs/launcher-redesign/build/).
// Usage: node scripts/screenshots.mjs http://localhost:4173   (after `npm run build` and `npm run preview`)
const { chromium } = require('playwright');
const { mkdirSync } = require('node:fs');
const { join } = require('node:path');

const base = process.argv[2] ?? 'http://localhost:4173';
const out = join(__dirname, '..', '..', '..', 'docs', 'launcher-redesign', 'build');
mkdirSync(out, { recursive: true });

const shots = [
  ['01-intro', '/?demo&page=intro', 350],
  ['02-auth', '/?demo&signedout&page=auth', 500],
  ['03-auth-browser', '/?demo&signedout&page=auth', 500, async (p) => p.getByRole('button', { name: 'Get a sign-in code' }).click()],
  ['04-setup-name', '/?demo&page=setup', 500],
  ['05-home', '/?demo&page=home', 600],
  ['06-games', '/?demo&page=games', 600],
  ['07-games-hover', '/?demo&page=games', 600, async (p) => p.locator('.card').first().hover()],
  ['08-game', '/?demo&page=game&game=island', 600],
  ['09-friends', '/?demo&page=friends', 600],
  ['10-transfers', '/?demo&page=friends&tab=Transfers', 600, async (p) => p.getByRole('tab', { name: 'Transfers' }).click().catch(() => p.getByRole('button', { name: 'Transfers' }).click())],
  ['11-library-saves', '/?demo&page=library', 600],
  ['12-library-files', '/?demo&page=library', 600, async (p) => p.getByRole('button', { name: 'Files' }).click()],
  ['13-host-sheet', '/?demo&page=game&game=island&sheet=host', 700],
  ['14-join-sheet', '/?demo&page=game&game=island&sheet=join', 700],
  ['15-controls-sheet', '/?demo&page=game&game=island&sheet=controls', 700],
  ['16-settings-sheet', '/?demo&page=home&sheet=settings', 700],
  ['17-settings-online', '/?demo&page=home&sheet=settings', 700, async (p) => p.getByRole('button', { name: 'Online', exact: true }).click()],
  ['18-send-file-sheet', '/?demo&page=friends&sheet=send-file', 700],
  ['19-game-setup-sheet', '/?demo&page=games&game=racing&sheet=setup', 700],
];

(async () => {
const browser = await chromium.launch();
const errors = [];
for (const [name, path, wait, act] of shots) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
  page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`${name}: ${m.text()}`); });
  await page.goto(base + path, { waitUntil: 'load' });
  await page.waitForTimeout(wait);
  try { if (act) { await act(page); await page.waitForTimeout(400); } } catch (e) { errors.push(`${name}: action failed ${e.message.split('\n')[0]}`); }
  await page.screenshot({ path: join(out, `${name}.jpg`), type: 'jpeg', quality: 82 });
  await page.close();
  console.log('shot', name);
}
await browser.close();
console.log(errors.length ? 'ERRORS:\n' + errors.join('\n') : 'no console errors');

})();
