// Load Google Analytics only after an explicit choice on this browser.
(function () {
    'use strict';
    const key = 'pzm.analytics.v1';
    const ids = ['G-NSJ08ST3JL', 'G-KYVRVKG3MZ'];
    const arabic = document.documentElement.lang.startsWith('ar');
    const copy = arabic ? {
        settings: 'إعدادات ملفات الارتباط',
        title: 'ملفات تعريف الارتباط',
        message: 'هل تسمح باستخدام ملفات Google Analytics لمعرفة الصفحات التي تزورها وأزرار التواصل التي تضغط عليها؟ يمكنك تغيير اختيارك في أي وقت.',
        privacy: 'سياسة الخصوصية',
        allow: 'السماح بالتحليلات',
        decline: 'الضرورية فقط'
    } : {
        settings: 'Cookie settings',
        title: 'Analytics cookies',
        message: 'May we use Google Analytics cookies to see which pages you visit and which contact buttons you use? You can change your choice anytime.',
        privacy: 'Privacy policy',
        allow: 'Allow analytics',
        decline: 'Essential only'
    };

    function readChoice() {
        try { return localStorage.getItem(key); } catch { return null; }
    }

    function clearCookies() {
        for (const name of ['_ga', ...ids.map(id => '_ga_' + id.slice(2))]) {
            const expiry = name + '=; Max-Age=0; Path=/';
            document.cookie = expiry;
            document.cookie = expiry + '; Domain=' + location.hostname;
        }
    }

    function tag() { window.dataLayer.push(arguments); }
    let started = false;
    let enabled = false;
    function setAnalytics(allow) {
        ids.forEach(id => { window['ga-disable-' + id] = !allow; });
        if (!allow) {
            if (enabled) {
                window.gtag = undefined;
                tag('consent', 'update', { analytics_storage: 'denied' });
            }
            enabled = false;
            try { clearCookies(); } catch { /* Storage is disabled. */ }
            return;
        }
        if (enabled) return;
        enabled = true;
        window.dataLayer = window.dataLayer || [];
        window.gtag = tag;
        if (started) {
            tag('consent', 'update', { analytics_storage: 'granted' });
            return;
        }
        started = true;
        tag('consent', 'default', {
            analytics_storage: 'granted', ad_storage: 'denied',
            ad_user_data: 'denied', ad_personalization: 'denied'
        });
        tag('js', new Date());
        ids.forEach(id => tag('config', id, {
            allow_google_signals: false,
            allow_ad_personalization_signals: false
        }));
        const script = document.createElement('script');
        script.async = true;
        script.src = 'https://www.googletagmanager.com/gtag/js?id=' + ids[0];
        document.head.appendChild(script);
    }

    let choice = readChoice();
    setAnalytics(choice === 'allow');
    // Only honour an existing choice during the one-second WhatsApp handoff.
    if (location.pathname.startsWith('/go-whatsapp/')) return;

    document.addEventListener('DOMContentLoaded', function () {
        const settings = document.createElement('button');
        settings.type = 'button';
        settings.id = 'pzm-cookie-settings';
        settings.textContent = copy.settings;
        (document.querySelector('footer .footer-links, footer nav') || document.body).appendChild(settings);

        const panel = document.createElement('section');
        panel.id = 'pzm-consent';
        panel.setAttribute('aria-labelledby', 'pzm-consent-title');
        panel.innerHTML = '<div><strong id="pzm-consent-title">' + copy.title + '</strong>' +
            '<p>' + copy.message + ' <a href="/privacy-policy.html">' + copy.privacy + '</a></p></div>' +
            '<div class="pzm-choices"><button type="button" value="deny">' + copy.decline + '</button>' +
            '<button type="button" value="allow">' + copy.allow + '</button></div>';
        document.body.prepend(panel);
        settings.setAttribute('aria-controls', panel.id);
        function show(open) {
            panel.hidden = !open;
            settings.setAttribute('aria-expanded', String(open));
            panel.querySelectorAll('button').forEach(button => {
                button.setAttribute('aria-pressed', String(choice === button.value));
            });
        }
        function sync() {
            setAnalytics(choice === 'allow');
            show(choice !== 'allow' && choice !== 'deny');
        }
        show(choice !== 'allow' && choice !== 'deny');
        settings.addEventListener('click', function () {
            show(true);
            panel.querySelector('button').focus({ preventScroll: true });
        });
        panel.addEventListener('click', function (event) {
            if (event.target.tagName !== 'BUTTON') return;
            const changing = choice === 'allow' || choice === 'deny';
            choice = event.target.value;
            try { localStorage.setItem(key, choice); } catch { /* This page only. */ }
            sync();
            if (changing) settings.focus({ preventScroll: true });
        });
        window.addEventListener('storage', function (event) {
            if (event.key === key || event.key === null) {
                choice = readChoice();
                sync();
            }
        });
        window.addEventListener('pageshow', function (event) {
            if (event.persisted) {
                choice = readChoice();
                sync();
            }
        });
    });
})();
