// Browser fallback smoke test. No routes, provider calls or business mutations are simulated.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

async function check() {
  const baseURL = process.argv[2];
  assert.equal(new URL(baseURL).hostname, '127.0.0.1');
  const password = process.env.DEMO_PASSWORD;
  delete process.env.DEMO_PASSWORD;
  const options = {executablePath:process.env.CHROME_PATH};
  const phone = {baseURL,viewport:{width:360,height:740},hasTouch:true,isMobile:true};
  const browser = await chromium.launch(options);
  let manifest;
  try {
    const page = await browser.newPage(phone);
    page.setDefaultTimeout(7000);
    const cold = await page.goto('/work/');
    assert.equal(cold.status(),401);
    assert.match(cold.headers()['cache-control'],/no-store/);
    const link = await page.getAttribute('link[rel=manifest]','href');
    assert.equal(link,'/static/mobile/v1/work.webmanifest');
    const response = await page.request.get(link);
    assert.equal(response.status(),200);
    manifest = await response.json();
    assert.equal(manifest.start_url,'/work/');
    assert.equal(manifest.scope,'/');
    for (const icon of manifest.icons) {
      const url = new URL(icon.src, response.url());
      assert.equal(url.origin,baseURL);
      assert.equal(await page.evaluate(async src => {
        const image = new Image();
        image.src = src;
        await image.decode();
        return image.width + 'x' + image.height;
      },url.href),icon.sizes);
    }
    await page.getByRole('link',{name:'Go to staff sign in'}).click();
    await page.fill('#username','operator01');
    await page.fill('#password',password);
    await page.click('#session-form button');
    await page.waitForURL('**/work/');
    await page.locator('nav[aria-label=Operator]').waitFor();
    assert.equal(await page.getAttribute('link[rel=manifest]','href'),link);
    assert.equal(await page.locator('a[href="/messages/"]').count(),0);
    const session = await page.context().newCDPSession(page);
    const parsed = await session.send('Page.getAppManifest');
    assert.deepEqual(parsed.errors.filter(error => error.critical),[]);
    assert.equal(JSON.parse(parsed.data).start_url,manifest.start_url);
    assert.equal(await page.evaluate(()=>matchMedia('(display-mode: browser)').matches),true);
    assert.equal(await page.evaluate(()=>innerWidth),360);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.equal(await page.evaluate(async()=> (await navigator.serviceWorker.getRegistrations()).length),0);
    const separate = await browser.newPage(phone);
    assert.equal((await separate.goto('/collections/')).status(),401);
    assert.equal((await page.request.get('/api/messages/')).status(),403);
    assert.equal((await page.request.get('/static/mobile/release/c01/work.html')).status(),404);
    assert.equal((await page.request.get('/static/mobile/tests/c04.cjs')).status(),404);
    await page.locator('#session-form button').click();
    await page.waitForURL('**/login/');
    console.log('C10 Chrome', browser.version(), '360px browser fallback and profile isolation passed');
  } finally {
    await browser.close();
  }
  const restarted = await chromium.launch(options);
  try {
    const page = await restarted.newPage(phone);
    assert.equal((await page.goto(manifest.start_url)).status(),401);
    assert.equal(await page.locator('nav').count(),0);
    assert.doesNotMatch(await page.innerText('body'),/operator01/);
    console.log('C10 fresh browser launch after logout passed');
  } finally {
    await restarted.close();
  }
}
check().catch(error => { console.error(error); process.exitCode = 1; });
