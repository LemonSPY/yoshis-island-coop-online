const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const dir = __dirname, out = process.argv[2];
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  for (const [f, n] of [['home', '1-home'], ['friends', '2-friends-lobbies'], ['coop', '3-coop-conversions-sync']]) {
    await p.goto('file://' + path.join(dir, f + '.html'));
    await p.waitForLoadState('networkidle');
    await p.screenshot({ path: path.join(out, n + '.png'), fullPage: true });
  }
  await b.close();
})();
