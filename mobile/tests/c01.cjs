// Run with a local Playwright Core install, outside the production build.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const path = require('node:path');

async function check() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH});
  try {
    const page = await browser.newPage({viewport:{width:360,height:800}, timezoneId:'America/New_York'});
    const external = [];
    page.on('request', req => { if (!req.url().startsWith('file:')) external.push(req.url()); });
    page.on('pageerror', error => { throw error; });
    await page.goto(pathToFileURL(path.join(__dirname,'../release/c01/work.html')).href);
    assert.match(await page.locator('header').innerText(), /MOCK DATA/);
    for (const width of [360,180]) {
      await page.setViewportSize({width,height:800});
      const checkWidth = async () => assert(await page.evaluate(() =>
        document.documentElement.scrollWidth <= innerWidth &&
        [...document.querySelectorAll('button,summary,select')].every(control =>
          !control.offsetWidth || (control.offsetWidth >= 44 && control.offsetHeight >= 44))));
      await checkWidth();
      assert.match(await page.locator('article').innerText(), /6:00\s*AM/);
      assert.equal(await page.locator('time').getAttribute('datetime'), '2027-06-12');
      if (width === 360 && process.env.C01_SCREENSHOT) {
        await page.screenshot({path:process.env.C01_SCREENSHOT, fullPage:true});
      }
      await page.locator('summary').click();
      assert.match(await page.locator('details').innerText(), /#41 · Version 3/);
      await checkWidth();
      await page.selectOption('select','operator02');
      assert(!await page.locator('article').isVisible());
      assert.doesNotMatch(await page.locator('body').innerText(), /Simrol|T01|#41/);
      await checkWidth();
      await page.locator('#reset').click();
      await page.locator('#next').dblclick();
      assert.equal(await page.locator('time').getAttribute('datetime'), '2027-06-14');
      assert(await page.locator('.empty').isVisible());
      await page.locator('#previous').dblclick();
      assert.equal(await page.locator('article:visible').count(), 1);
    }
    assert.deepEqual(external, []);
    console.log('C01 passed at 360px and 180px, including empty states and repeat taps.');
  } finally {
    await browser.close();
  }
}
check().catch(error => { console.error(error); process.exitCode = 1; });
