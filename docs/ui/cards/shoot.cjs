const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
const dir = process.argv[2], out = process.argv[3], dsf = +(process.argv[4]||1);
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: dsf });
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.html')).sort()) {
  await p.goto('file://' + dir + '/' + f); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300);
  await p.screenshot({ path: out + '/' + f.replace('.html', '.jpg'), type: 'jpeg', quality: 88 });
}
await b.close();
})();
