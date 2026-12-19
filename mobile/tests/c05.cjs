const assert = require('node:assert/strict');

// Use C04's scoped browser session and synthetic JPEG. No real jobs or bills.
module.exports = async function finishChecks(page, good) {
  const requests = [];
  const receipts = new Map();
  let outcome = 'reject';
  await page.route('**/jobs/7/finish/',async route => {
    const req = route.request();
    const headers = req.headers();
    const data = await new Response(req.postDataBuffer(), {
      headers:{'content-type':headers['content-type']}
    }).formData();
    const key = headers['idempotency-key'];
    requests.push({key,csrf:headers['x-csrftoken'],keys:[...data.keys()].sort(),
      final:data.get('final'),idle:data.get('idle'),acres:data.get('acres'),assent:data.get('assent'),
      photo:Buffer.from(await data.get('photo').arrayBuffer())});
    if (outcome==='reject') return route.fulfill({status:413,json:{code:'too_large'}});
    if (outcome==='conflict') return route.fulfill({status:409,json:{code:'duplicate_reference'}});
    if (!receipts.has(key)) {
      receipts.set(key,{id:7,status:'finished',event:94});
      return route.abort();
    }
    return route.fulfill({json:receipts.get(key)});
  });
  async function prepare() {
    await page.goto('/work/');
    await page.fill('[name=final]','104');
    await page.fill('[name=idle]','1');
    await page.fill('[name=acres]','3');
  }
  async function agree() {
    await page.setInputFiles('#picker',good);
    await page.locator('#photo').waitFor();
    await page.click('#preview');
    await page.click('#accept');
  }
  await prepare();
  await agree();
  await page.click('#finish');
  await page.getByText(/Photo rejected/).waitFor();
  assert(!await page.isVisible('#finish'));
  assert.equal(await page.inputValue('[name=final]'),'104');
  outcome = 'conflict';
  await agree();
  await page.click('#finish');
  await page.getByText(/conflicts with the original/).waitFor();
  assert.notEqual(requests[0].key,requests[1].key);
  assert(!await page.isVisible('#finish'));
  outcome = 'lost';
  await prepare();
  await agree();
  await page.locator('#finish').evaluate(b=>{b.click();b.click();});
  await page.getByText('Retry same finish').waitFor();
  assert.equal(requests.length,3);
  assert(await page.isDisabled('#choose'));
  assert(!await page.isVisible('#revise'));
  await page.evaluate(()=>{window.dispatchEvent(new Event('offline'));window.dispatchEvent(new Event('online'));});
  await page.click('#finish');
  await page.getByText(/Job #7 finished/).waitFor();
  assert.equal(requests.length,4);
  const original = requests[2];
  assert.deepEqual(requests[3],original);
  assert.match(original.key,/^[0-9a-f-]{36}$/);
  assert(original.csrf);
  assert.deepEqual(original.keys,['acres','assent','final','idle','photo']);
  assert.deepEqual([original.final,original.idle,original.acres,original.assent],['104','1','3','true']);
  assert.deepEqual(original.photo,good.buffer);
  assert.equal(receipts.size,1);
  assert.equal(await page.getAttribute('#open-cash','href'),'/collections/');
  assert(!await page.isVisible('#photo'));
  console.log('C05 multipart, correction, conflict and lost response checks passed');
};
