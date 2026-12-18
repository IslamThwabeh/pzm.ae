// Run with playwright-cli run-code --filename scripts/check-consent.js on a local preview.
async (page) => {
  const origin = page.url().match(/^http:\/\/(?:127\.0\.0\.1|localhost):\d+/)?.[0];
  if (!origin) throw new Error('Open the local preview first');
  const assert = (ok, message) => { if (!ok) throw new Error(message); };
  const context = page.context();
  const external = [];
  await context.route('**/*', route => {
    const url = route.request().url();
    if (url.startsWith(origin + '/')) return route.continue();
    if (url.startsWith('https://fonts.googleapis.com/')) return route.fulfill({ contentType: 'text/css', body: ' ' });
    external.push(url);
    return route.abort();
  });
  await context.addInitScript(() => {
    window.open = () => null;
    document.addEventListener('click', e => { if (e.target.closest('a')) e.preventDefault(); }, true);
    sessionStorage.setItem('pzm_whatsapp_channel_popup_dismissed', 'true');
  });
  const visit = async path => page.goto(origin + path, { waitUntil: 'load' });
  const choose = value => page.locator('#pzm-consent button[value=' + value + ']').click({ timeout: 3000 });
  const settings = page.locator('#pzm-cookie-settings');
  const events = () => page.evaluate(() => (window.dataLayer || []).filter(x => x[0] === 'event').map(x => [x[1], x[2]]));
  const tracking = () => external.filter(url => /googletagmanager|google-analytics|analytics\.google|doubleclick|connect\.facebook/.test(url));
  await page.evaluate(() => localStorage.removeItem('pzm.analytics.v1'));
  await page.setViewportSize({ width: 390, height: 844 });
  await visit('/');
  assert(await page.locator('#pzm-consent').isVisible(), 'Missing first choice');
  await page.locator('a[href^="tel:"]').first().evaluate(a => a.click());
  await choose('deny');
  await visit('/ar/about.html');
  assert(!await page.locator('#pzm-consent').isVisible(), 'Refusal did not persist');
  assert(!tracking().length && !(await events()).length, 'Tracking before consent');
  await settings.click({ timeout: 3500 });
  await choose('allow');
  await page.waitForTimeout(200);
  assert(tracking().length === 1, 'Expected a single tag loader');
  const config = await page.evaluate(() => window.dataLayer.map(x => [...x]));
  assert(config.filter(x => x[0] === 'config').length === 2 && config[0][2].ad_storage === 'denied', 'Incorrect tag setup');
  const checked = [];
  async function check(selector, expected) {
    const n = (await events()).length;
    await page.locator(selector).first().evaluate(a => a.click(), undefined, { timeout: 2500 });
    const batch = (await events()).slice(n);
    assert(batch.map(x => x[0]).join(',') === expected, page.url() + selector + JSON.stringify(batch));
    assert(!JSON.stringify(batch).includes('wa.me'), 'Message included in event');
  }
  const product = 'pzm_whatsapp_click,select_item,generate_lead';
  for (const lang of ['/', '/ar/']) {
    for (const kind of ['brand-new', 'buy-used']) {
      await visit(lang + 'services/' + kind + '.html');
      await check('.inventory-item', product);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Horizontal overflow');
      checked.push(lang + kind);
    }
    await visit(lang + 'services/buy-iphone.html');
    await check('[data-iphone-model]', product);
    await check('.launch-enquiry', product);
    await visit(lang + 'iphone-18-pro-dubai.html');
    await check('.product-enquiry', product);
    await visit(lang + 'services/iphone-device-care-al-barsha.html');
    await page.evaluate(() => {
      const form = document.querySelector('.repair-enquiry');
      form.querySelectorAll('select').forEach(s => s.selectedIndex = 1);
      form.requestSubmit();
    });
    assert((await events()).at(-1)[1].lead_type === 'service_enquiry', 'Service enquiry');
    await visit(lang);
    await check('a[href^="tel:"]', 'pzm_call_click');
    await check('a[href^="https://wa.me"]', 'pzm_whatsapp_click');
    await check('a[href^="https://maps.app.goo.gl"]', 'pzm_directions_click');
    await check('a[data-whatsapp-channel-link]', 'pzm_whatsapp_channel_click');
    await page.setViewportSize({ width: 1280, height: 900 });
  }
  await visit('/');
  await page.evaluate(() => {
    const date = document.getElementById('apptDate');
    date.stepUp();
    date.dispatchEvent(new Event('change'));
    document.getElementById('apptName').value = 'TestPrivateName';
    document.getElementById('apptPhone').value = '0000000000';
    document.querySelector('.time-slot:not([disabled])').click();
    window.bookAppointment();
  });
  const booking = await events();
  assert(booking.filter(x => x[0] === 'generate_lead' && x[1].lead_type === 'booking_request').length === 1, 'Booking event');
  assert(!/TestPrivateName|0000000000|wa\.me/.test(JSON.stringify(booking)), 'Booking details leaked');
  await page.evaluate(() => { document.cookie = '_ga=sample; path=/'; });
  await settings.click();
  await choose('deny');
  await check('a[href^="tel:"]', '');
  assert(await page.evaluate(() => !document.cookie.includes('_ga=') && typeof window.gtag === 'undefined'), 'Withdrawal failed');
  const requests = tracking().length;
  await visit('/ar/blog/should-you-wait-iphone-18-dubai-or-buy-iphone-17-now/');
  assert(tracking().length === requests && !await page.locator('#pzm-consent').isVisible(), 'Revocation did not persist');
  return { passed: true, checked, events: 'product, booking, service, call, WhatsApp, channel, directions' };
}
