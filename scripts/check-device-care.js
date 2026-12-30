// Run via playwright-cli run-code --filename scripts/check-device-care.js on a local preview.
async page => {
  const origin = new URL(page.url()).origin;
  if (!/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(origin)) throw Error('Use a local preview');
  const context = await page.context().browser().newContext();
  const errors = [];
  const check = (ok, detail) => { if (!ok) errors.push(detail); };
  let submissions = 0;
  try {
    await context.route('**/*', route => route.request().url().startsWith(origin + '/') ? route.continue() : route.abort());
    await context.addInitScript(() => {
      if (!location.origin.startsWith('http://')) return;
      sessionStorage.setItem('pzm_whatsapp_channel_popup_dismissed', 'true');
      window.open = url => { window.lastMessage = url; };
      document.addEventListener('click', e => {
        if (e.target.closest('a[href^="https://wa.me"],a[href^="tel:"]')) e.preventDefault();
      }, true);
    });
    const tab = await context.newPage();
    tab.setDefaultTimeout(4500);
    tab.on('pageerror', error => errors.push(error.message));
    tab.on('response', r => { if (r.status() >= 400) errors.push(r.url()); });
    const visit = path => tab.goto(origin + path, {waitUntil:'load'});
    const events = () => tab.evaluate(() => (window.dataLayer || []).filter(x => x[0] === 'event' && x[1] === 'pzm_whatsapp_click').map(x => x[2]));
    const submit = async () => {
      const form = tab.locator('.repair-enquiry');
      await form.locator('select[name=model]').selectOption({index:1});
      await form.locator('select[name=issue]').selectOption({index:1});
      await form.locator('button').click();
      const url = new URL(await tab.evaluate(() => window.lastMessage));
      check(url.origin + url.pathname === 'https://wa.me/971528026677', 'wrong number');
      for (const value of await form.locator('option:checked').allTextContents()) {
        check(url.searchParams.get('text').includes(value), 'missing selection ' + value);
      }
      submissions++;
    };
    await visit('/services/laptop-care-al-barsha.html');
    await tab.locator('#pzm-consent button[value=deny]').click();
    await submit();
    check(!(await events()).length, 'Tracking without consent');
    await tab.locator('#pzm-cookie-settings').click();
    await tab.locator('#pzm-consent button[value=allow]').click();
    for (const width of [360, 1280]) {
      await tab.setViewportSize({width,height:900});
      for (const prefix of ['/','/ar/']) {
        const hub = prefix + 'services/device-care-al-barsha.html';
        await visit(hub);
        const routes = await tab.locator('.care-index a').evaluateAll(links => links.map(a => a.pathname));
        check(routes.length === 7, 'Missing device category');
        for (const path of [prefix, hub, ...routes, prefix+'blog/ps5-no-signal-dubai/',prefix+'blog/laptop-not-charging-al-barsha/']) {
          await visit(path);
          const scope = path + ' ' + width;
          const dest = prefix === '/' ? '/ar' + path : path.slice(3);
          check(await tab.locator('[data-language-switch]').getAttribute('href') === dest, 'Language ' + scope);
          check(await tab.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Overflow ' + scope);
          check(await tab.locator('#navLinks a[href="'+hub+'"]').count() === 1, 'Navigation ' + scope);
          if (routes.includes(path)) await submit();
          else await tab.locator('.care-action').first().click();
          const category = await tab.locator('[data-repair]').first().getAttribute('data-repair');
          const recorded = await events();
          check(recorded.length === 1 && recorded[0].event_label === 'repair_' + category &&
            recorded[0].page_language === (prefix === '/' ? 'en' : 'ar') &&
            recorded[0].page_path === path && !JSON.stringify(recorded).includes('wa.me'), 'Tracking ' + scope);
          if (routes.includes(path)) {
            await tab.locator('main a[href^="https://wa.me"]').first().click();
            const direct = await events();
            check(direct.length === 2 && direct[1].event_label === 'repair_' + category, 'Direct ' + scope);
          }
        }
      }
    }
    if (errors.length) throw Error(errors.join('\n'));
    return {submissions, pages:44};
  } finally { await context.close(); }
}
