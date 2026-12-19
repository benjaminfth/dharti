const assert = require("node:assert/strict")
const { chromium } = require("playwright-core")

async function test() {
  const baseURL = process.argv[2]
  assert.equal(new URL(baseURL).hostname, "127.0.0.1")
  const password = process.env.DEMO_PASSWORD
  delete process.env.DEMO_PASSWORD
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH})
  try {
    const page = await browser.newPage({baseURL})
    page.setDefaultTimeout(6000)
    const errors = []
    page.on("pageerror", error => {
      errors.push(error.message)
      console.error(error.message)
    })
    await page.goto("/login/")
    await page.fill("#username", "dispatcher")
    await page.fill("#password", password)
    await page.click("#session-form button")
    await page.click('a[href="/messages/"]')
    const button = name => page.getByRole("button", {name, exact:true})
    await page.getByText("Pending", {exact:true}).waitFor()
    await page.getByText("Needs review", {exact:true}).waitFor()
    assert.equal(await button("Send").count(), 1)
    await button("Send").click()
    await button("Cancel").click()
    await button("Send").click()
    await button("Confirm send").evaluate(b => { b.click(); b.click() })
    await page.getByText("Queued", {exact:true}).waitFor()
    await button("Refresh status").first().click()
    await page.getByText("Delivered", {exact:true}).waitFor()
    assert.equal(await button("Send").count(), 0)
    assert.match(await page.innerText("main"), /राम जी/)
    assert.deepEqual(errors, [])
    if (process.env.C02_SCREENSHOT) {
      await page.screenshot({path:process.env.C02_SCREENSHOT.replace(/\.png$/, "-messages.png")})
    }
  } finally {
    await browser.close()
  }
}
test().catch(error => { console.error(error); process.exitCode = 1 })
