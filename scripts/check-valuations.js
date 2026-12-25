// Run via playwright-cli run-code --filename scripts/check-valuations.js on a local preview.
async (page) => {
  const origin = new URL(page.url()).origin;
  if (!/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(origin)) throw Error('Use a local preview');
  const ctx = await page.context().browser().newContext();
  const errors = [];
  const check = (ok, detail) => { if (!ok) errors.push(detail); };
  const details = 'services/sell-gadgets.html';
  const guide = 'blog/used-iphone-trade-in-price-guide-dubai-2026/';
  const routes = ['', details, guide, 'services/used-macbook-air-dubai.html', 'iphone-18-pro-dubai.html'];
  const paths = routes.flatMap(path => ['/' + path, '/ar/' + path]).concat([
    '/services/sell-gadgets-al-barsha.html', '/blog.html', '/ar/blog/',
    '/ar/blog/best-used-iphone-students-dubai-2026/',
    '/ar/blog/gaming-laptop-vs-gaming-pc-dubai-2026/',
    '/ar/blog/sell-used-phone-dubai-best-trade-in-value-2026/',
    '/blog/sell-used-phone-dubai-best-trade-in-value-2026/',
    '/blog/cracked-screen-vs-replace-iphone-dubai-2026/'
  ]);
  let clicks = 0;
  try {
    await ctx.route('**/*', r => r.request().url().startsWith(origin + '/') ? r.continue() :
      r.request().url().startsWith('https://fonts.googleapis.com/') ? r.fulfill({ contentType: 'text/css', body: ' ' }) : r.abort());
    await ctx.addInitScript(() => {
      if (!location.origin.startsWith('http://')) return;
      sessionStorage.setItem('pzm_whatsapp_channel_popup_dismissed', 'true');
      document.addEventListener('click', e => {
        if (e.target.closest('a[href^="https://wa.me"]')) e.preventDefault();
      }, true);
    });
    const tab = await ctx.newPage();
    tab.on('pageerror', e => errors.push(e.message));
    tab.on('response', r => { if (r.status() >= 400) errors.push(r.url()); });
    const visit = path => tab.goto(origin + path, { waitUntil: 'load' });
    const events = () => tab.evaluate(() => (window.dataLayer || []).filter(x => x[0] === 'event').map(x => [x[1], x[2]]));
    await visit('/');
    await tab.locator('#pzm-consent button[value=deny]').click();
    await tab.locator('[data-valuation=pc]').click();
    check(!(await events()).length, 'Tracking before consent');
    await tab.locator('#pzm-cookie-settings').click();
    await tab.locator('#pzm-consent button[value=allow]').click();
    for (const width of [390, 1366]) {
      await tab.setViewportSize({ width, height: 900 });
      for (const path of paths) {
        await visit(path);
        const lang = path.startsWith('/ar/') ? 'ar' : 'en';
        await tab.waitForFunction(() => !document.querySelector('link[href*="/theme-"][media="print"]'), null, {timeout:5000});
        if (await tab.locator('.blog-post-image').count()) await tab.locator('.blog-post-image').first().evaluate(img => img.decode());
        if (await tab.locator('a[href="#contact"]').count()) check(await tab.locator('#contact').count() === 1, path + ' contact section');
        const state = await tab.evaluate(() => ({
          width: document.documentElement.scrollWidth, lang: document.documentElement.lang,
          count: document.querySelectorAll('h1').length, rtl: getComputedStyle(document.body).direction === 'rtl',
          placeholder: document.body.innerText.includes('Redirecting...'),
          links: [...document.querySelectorAll('[data-valuation]')].map(a => [a.dataset.valuation, a.href])
        }));
        check(state.width <= width && state.count === 1 && !state.placeholder && state.rtl === (lang === 'ar'), [path,width,state.width,state.count,state.rtl]);
        const short = path.replace(/^\/(ar\/)?/, '');
        const expected = short === '' ? ['phone','pc'] : short === details ? ['device','pc','phone'] :
          (short === guide || short.startsWith('blog/sell-used-phone-')) ? ['phone'] :
          short === 'services/sell-gadgets-al-barsha.html' ? ['device'] : [];
        check(state.links.map(item => item[0]).join() === expected.join(), path + ' labels');
        if (short === '') {
          const link = await tab.locator('.retail-extra a').first().getAttribute('href');
          check(link === (lang === 'ar' ? '/ar/' : '/') + details + '#valuation', path + ' checklist');
        }
        if (short === guide || short === details) {
          const langLink = await tab.locator('a[data-language-switch="true"]').first().getAttribute('href');
          check(langLink === (lang === 'ar' ? '/' : '/ar/') + short, path + ' language');
        }
        if (short === guide) {
          const text = await tab.locator('article.blog-post').innerText();
          check(await tab.locator('link[rel="stylesheet"][href*="/theme-"][media="print"]').count() === 0, path + ' deferred layout');
          check(!/AED|درهم|3,200|4,100/.test(text), path + ' estimates');
        }
        if (short === 'services/sell-gadgets-al-barsha.html') {
          check(await tab.locator('script[src*="store-status-"]').count() === 1, 'Store hours script count');
        }
        if (path === '/blog.html') check(await tab.locator('[data-blog-feed] .blog-card').count() > 0, 'Archive failed');
        for (const [kind, href] of state.links) {
          check(href.startsWith('https://wa.me/971528026677?text='), path + ' contact');
          if (short === details || short === guide) {
            const bg = await tab.locator('[data-valuation=' + kind + ']').evaluate(a => getComputedStyle(a).backgroundColor);
            check(bg !== 'rgba(0, 0, 0, 0)', [path,kind,'missing button background']);
          }
          const before = (await events()).length;
          await tab.locator('[data-valuation=' + kind + ']').click({timeout:4000});
          const added = (await events()).slice(before);
          const data = added[0]?.[1];
          check(added.length === 1 && added[0][0] === 'pzm_whatsapp_click' &&
            data.event_label === 'valuation_' + kind && data.page_path === path &&
            data.page_language === state.lang && !/wa\.me|971528026677|text=/.test(JSON.stringify(added)), [path,kind,added]);
          clicks++;
        }
      }
    }
    if (errors.length) throw Error(JSON.stringify([...new Set(errors)]));
    return {pages:paths.length, widths:[390,1366], clicks};
  } finally { await ctx.close(); }
}
