const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const dir = __dirname, out = process.argv[2], scale = Number(process.argv[3] || 2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1760, height: 1100 }, deviceScaleFactor: scale });
  for (const n of ['v3-1-home','v3-2-games','v3-3-game','v3-4-host']) {
    await p.goto('file://' + path.join(dir, n + '.html'));
    await p.waitForLoadState('networkidle');
    await p.screenshot({ path: path.join(out, n + '.png') });
  }
  await b.close();
})();
