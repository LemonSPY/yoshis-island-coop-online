const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const dir = __dirname, out = process.argv[2], scale = Number(process.argv[3] || 2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: scale });
  for (const n of ['1-home', '2-lobby', '3-saves', '4-controls']) {
    await p.goto('file://' + path.join(dir, n + '.html'));
    await p.waitForLoadState('networkidle');
    await p.screenshot({ path: path.join(out, n + '.png') });
  }
  await b.close();
})();
