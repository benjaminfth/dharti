// Called only by test_c02.py with a temporary account and loopback server.
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');

async function verify() {
  const baseURL = process.argv[2];
  assert.equal(new URL(baseURL).hostname, '127.0.0.1');
  const password = process.env.DEMO_PASSWORD;
  assert(password);
  delete process.env.DEMO_PASSWORD;
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH});
  try {
    const page = await browser.newPage({baseURL, viewport:{width:360,height:740}});
    await page.clock.install();
    page.setDefaultTimeout(8000);
    const errors = [], posts = [];
    page.on('pageerror', err => errors.push(err.message));
    page.on('request', req => {
      if (req.method() === 'POST') {
        posts.push([new URL(req.url()).pathname, Boolean(req.headers()['x-csrftoken'])]);
      }
    });
    async function layout() {
      for (const width of [180,360]) {
        await page.setViewportSize({width,height:740});
        assert(await page.evaluate(() =>
          document.documentElement.scrollWidth <= innerWidth &&
          [...document.querySelectorAll('button, a, input:not([type=hidden])')]
            .filter(el => el.getClientRects().length)
            .every(el => el.offsetWidth >= 44 && el.offsetHeight >= 44)));
      }
    }
    async function signIn(user, secret) {
      await page.locator('#username').fill(user);
      await page.locator('#password').fill(secret);
      await page.locator('#session-form button').evaluate(button => { button.click(); button.click(); });
    }
    async function privateHidden() {
      await page.getByRole('heading', {name:'Sign in again'}).waitFor();
      assert.doesNotMatch(await page.locator('body').innerText(), /operator01|Schedule unavailable/);
      assert.equal(await page.locator('nav').count(),0);
    }
    const anonymous = await page.goto('/work/');
    assert.equal(anonymous.status(),401);
    assert.match(anonymous.headers()['cache-control'], /no-store/);
    await privateHidden();
    await page.getByRole('link').click();
    await layout();
    await signIn('operator01','invalid-test-password');
    await page.getByRole('alert').waitFor();
    assert.match(await page.getByRole('alert').innerText(), /Sign-in failed/);
    assert.equal(await page.locator('#password').inputValue(), '');
    assert.equal(await page.locator('nav').count(),0);
    assert.deepEqual(posts,[['/login/',true]]);
    await signIn('operator01',password);
    await page.waitForURL('**/work/');
    await page.getByText(/Operator · operator01/).waitFor();
    assert.equal(await page.locator('[aria-current]').innerText(),'Work');
    await layout();
    if (process.env.C02_SCREENSHOT) await page.screenshot({path:process.env.C02_SCREENSHOT});
    await page.getByRole('link',{name:'Cash'}).click();
    await page.waitForURL('**/collections/');
    assert.equal(await page.locator('[aria-current]').innerText(),'Cash');
    await layout();
    await page.context().setOffline(true);
    await page.locator('#session-form button').click();
    await page.getByText(/Sign-out not confirmed/).waitFor();
    await page.context().setOffline(false);
    assert.deepEqual(posts,[['/login/',true],['/login/',true],['/logout/',true]]);
    posts.length = 0;
    await page.locator('#session-form button').evaluate(button => { button.click(); button.click(); });
    await page.waitForURL('**/login/');
    assert.deepEqual(posts,[['/logout/',true]]);
    await page.goBack();
    await privateHidden();
    await page.goto('/login/');
    await signIn('operator01',password);
    await page.waitForURL('**/work/');
    await page.context().clearCookies();
    await page.getByRole('link',{name:'Cash'}).click();
    await privateHidden();
    await page.goto('/login/');
    await signIn('operator01',password);
    await page.waitForURL('**/work/');
    await page.context().clearCookies();
    await page.clock.fastForward(7202000);
    await privateHidden();
    await page.goto('/login/');
    await signIn('mechanic',password);
    await page.waitForURL('**/fleet/');
    const forbidden = await page.goto('/collections/');
    assert.equal(forbidden.status(),403);
    assert.equal(await page.locator('nav').count(),0);
    assert.deepEqual(errors,[]);
    console.log('C02 Chrome checks passed');
  } finally {
    await browser.close();
  }
}
verify().catch(error => { console.error(error); process.exitCode = 1; });
