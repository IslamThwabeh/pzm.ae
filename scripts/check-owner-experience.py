"""Validate owner-approved retail pages, inventory parity and sitemap targets."""
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
import json
import re
import xml.etree.ElementTree as ET
from catalogue_images import feed_image

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    'index.html', 'ar/index.html', 'iphone-18-pro-dubai.html',
    'ar/iphone-18-pro-dubai.html', 'services/iphone-device-care-al-barsha.html',
    'ar/services/iphone-device-care-al-barsha.html',
    'services/macbook-repair-al-barsha.html', 'ar/services/macbook-repair-al-barsha.html',
    'services/index.html', 'ar/services/index.html',
    'services/brand-new.html', 'ar/services/brand-new.html', 'services/buy-used.html', 'ar/services/buy-used.html',
    'services/gaming-pc.html', 'ar/services/gaming-pc.html',
    'services/accessories.html', 'ar/services/accessories.html',
    'services/sell-gadgets.html', 'ar/services/sell-gadgets.html',
]


for prefix in ('', 'ar/'):
    for category in ('device', 'mobile-phone', 'laptop', 'desktop-pc', 'gaming-pc', 'playstation'):
        PAGES.append(f'{prefix}services/{category}-care-al-barsha.html')
    for slug in ('laptop-not-charging-al-barsha', 'ps5-no-signal-dubai'):
        PAGES.append(f'{prefix}blog/{slug}/index.html')


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links, self.assets, self.json = [], [], []
        self.h1 = 0
        self.canonical = []
        self.title = ''
        self.buffer = None
        self.in_title = False
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'h1':
            self.h1 += 1
        if tag == 'title':
            self.in_title = True
        if tag == 'a':
            self.links.append(a.get('href', ''))
        if tag in ('img', 'script') and a.get('src'):
            self.assets.append(a['src'])
        if tag == 'img' and a.get('srcset'):
            for candidate in a['srcset'].split(','):
                self.assets.append(candidate.strip().split()[0])
        if tag == 'meta' and (a.get('property') == 'og:image' or a.get('name') == 'twitter:image'):
            if a.get('content', '').startswith('https://pzm.ae/'):
                self.assets.append(urlparse(a['content']).path)
        if tag == 'link':
            if a.get('rel') == 'stylesheet':
                self.assets.append(a['href'])
            if a.get('rel') == 'canonical':
                self.canonical.append(a['href'])
        if tag == 'script' and a.get('type') == 'application/ld+json':
            self.buffer = ''

    def handle_data(self, data):
        if self.buffer is not None:
            self.buffer += data
        if self.in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False
        if tag == 'script' and self.buffer is not None:
            self.json.append(json.loads(self.buffer))
            self.buffer = None


def local_target(route, page):
    clean = unquote(urlparse(route).path)
    target = ROOT / clean.lstrip('/') if clean.startswith('/') else page.parent / clean
    return target / 'index.html' if target.is_dir() else target


for name in PAGES:
    file = ROOT / name
    source = file.read_text(encoding='utf-8')
    p = Page(source)
    assert p.h1 == 1, (name, 'Expected one H1')
    assert len(p.title) <= 60, (name, 'Title too long', p.title)
    assert len(p.canonical) == 1 and p.json, (name, 'Missing canonical/schema')
    assert not re.search(r'\b(?:Al Quoz|Dubai Marina|Jumeirah|Tecom|JLT|JVC|JVT)\b', source, re.I), name
    for asset in p.assets:
        if not urlparse(asset).scheme and not asset.startswith('//'):
            assert local_target(asset, file).is_file(), (name, 'Missing asset', asset)
    for link in p.links:
        if link.startswith(('https://wa.me/', 'http://wa.me/')):
            parsed = urlparse(link)
            assert parsed.path == '/971528026677', (name, 'Incorrect contact number')
            message = parse_qs(parsed.query).get('text', [''])[0]
            assert message.endswith(('via pzm.ae', '(via pzm.ae)')), (name, message)
        elif link and not urlparse(link).scheme and not link.startswith(('#', '//')):
            target = local_target(link, file)
            assert target.is_file(), (name, 'Missing destination', link)
            fragment = urlparse(link).fragment
            if fragment and target.suffix == '.html':
                assert re.search(r'id=["\']' + re.escape(fragment) + r'["\']', target.read_text(encoding='utf-8')), (name, 'Missing anchor', link)
    print('Page PASS:', name)

for language in ('', 'ar/'):
    source = (ROOT / language / 'index.html').read_text(encoding='utf-8')
    tiles = re.findall(r'<a class="retail-tile(?: selling-tile)?"[\s\S]*?</a>', source)
    hero = re.search(r'<section class="storefront showcase">([\s\S]*?)</section>', source)[1]
    assert re.findall(r'href="([^"]+)"', hero) == [
        f'/{language}services/brand-new.html', f'/{language}services/buy-used.html'
    ]
    assert len(tiles) == 6
    for pos, service in [(1, 'iphone-device-care-al-barsha'), (2, 'macbook-repair-al-barsha'), (5, 'gaming-pc')]:
        assert f'href="/{language}services/{service}.html"' in tiles[pos]
    assert source.count('fetchpriority="high"') == 1 and 'fetchpriority="high"' in hero
    assert f'href="/{language}iphone-18-pro-dubai.html"' in tiles[0]
    selling_tiles = [tile for tile in tiles if 'class="retail-tile selling-tile"' in tile]
    assert len(selling_tiles) == 2
    for tile, device in zip(selling_tiles, ('phone', 'PC')):
        message = parse_qs(urlparse(re.search(r'href="([^"]+)"', tile)[1]).query)['text'][0]
        assert 'بيع' in message or 'sell' in message
        assert ('هاتف' in message or 'phone' in message) if device == 'phone' else ('كمبيوتر' in message or 'PC' in message)
    assert source.index('retail-grid') < source.index('id="visit"')
    for route in ('services/iphone-device-care-al-barsha.html', 'services/macbook-repair-al-barsha.html'):
        assert f'href="/{language}{route}"' in source
    channel = 'https://whatsapp.com/channel/0029VbDKyOU6hENr1ktFAq1a'
    shortcuts = re.search(r'<div class="retail-extra">(.*?)</div>', source, re.S)[1]
    assert channel in shortcuts and 'data-whatsapp-channel-link' in shortcuts, (language, 'Missing permanent channel link')
    navbar_assets = re.findall(r'<script[^>]*src="([^"]*navbar[^\"]+)"', source)
    assert len(navbar_assets) == 1
    assert local_target(navbar_assets[0], ROOT / language / 'index.html').read_bytes() == (ROOT / 'js/navbar.js').read_bytes(), (language, 'Deployed navbar differs from source')
    for kind, count in [('brand-new', 17), ('buy-used', 86)]:
        source = (ROOT / language / f'services/{kind}.html').read_text(encoding='utf-8')
        assert source.count('class="inventory-item"') == count, (language, kind)

for kind in ('brand-new', 'buy-used'):
    inventories = []
    for language in ('', 'ar/'):
        source = (ROOT / language / f'services/{kind}.html').read_text(encoding='utf-8')
        names = re.findall(r'<span class="item-name">(.*?)</span>', source)
        prices = re.findall(r'<span class="item-price(?: enquiry-price)?">(.*?)</span>', source)
        prices = ['enquiry-only' if p in ("Ask for today's price", 'اسأل عن سعر اليوم') else p for p in prices]
        inventories.append(list(zip(names, prices)))
    assert inventories[0] == inventories[1], (kind, 'EN/AR inventory differs')

feed = ET.parse(ROOT / 'product-feed.xml')
items = feed.findall('.//item')
assert items, 'Merchant feed is unexpectedly empty'
google = {'g': 'http://base.google.com/ns/1.0'}
iphone = [item for item in items if item.find('g:title', google).text.startswith('iPhone 18')]
assert not iphone, 'Enquiry-only iPhone 18 models must not publish fixed merchant prices'

# Every priced website listing must have the same name, price and condition in the feed.
# Counter preserves separate units whose public descriptions happen to be identical.
website_offers = []
for kind, condition in [('brand-new', 'new'), ('buy-used', 'used')]:
    source = (ROOT / f'services/{kind}.html').read_text(encoding='utf-8')
    for card in re.findall(r'<a class="inventory-item"[\s\S]*?</a>', source):
        name = re.search(r'<span class="item-name">(.*?)</span>', card)[1]
        price = re.search(r'<span class="item-price(?: enquiry-price)?">(.*?)</span>', card)[1]
        if price.endswith(' AED') and feed_image(unescape(name)):
            website_offers.append((unescape(name), f"{int(price[:-4].replace(',', '')):.2f} AED", condition))
feed_offers = [(node.find('g:title', google).text, node.find('g:price', google).text,
                node.find('g:condition', google).text) for node in items]
assert Counter(website_offers) == Counter(feed_offers), 'Merchant feed differs from priced website listings with confirmed model/colour images'
for language in ('', 'ar/'):
    source = (ROOT / language / 'services/brand-new.html').read_text(encoding='utf-8')
    for item in re.findall(r'<a class="inventory-item"[\s\S]*?</a>', source):
        if re.search(r'<span class="item-name">iPhone 18', item):
            assert not re.search(r'\b\d[\d,]*(?:\.\d+)?\s*AED\b', unquote(item), re.I), item
            assert ('Ask for today' in item or 'اسأل عن سعر اليوم' in item)

sitemap = ET.parse(ROOT / 'sitemap.xml')
locations = [node.text for node in sitemap.findall('.//{*}loc')]
assert len(locations) == len(set(locations)), 'Duplicate sitemap entries'
manifest = json.loads((ROOT / 'assets/v20261212/asset-manifest.json').read_text(encoding='utf-8'))
for asset, deployed in manifest.items():
    assert (ROOT / asset).read_bytes() == (ROOT / deployed.lstrip('/')).read_bytes(), asset
for location in locations:
    target = local_target(urlparse(location).path, ROOT / 'index.html')
    assert target.is_file(), ('Sitemap destination missing', location)
    source = target.read_text(encoding='utf-8')
    for asset in ('js/analytics-consent.js', 'css/analytics-consent.css', 'js/navbar.js'):
        assert source.count(manifest[asset]) == 1, (location, asset)
    assert 'googletagmanager.com/gtag/' not in source, ('Unconditional Google tag', location)
    assert not re.search(r'<meta\b[^>]*\bcontent=["\'][^"\']*noindex', source, re.I), location
    assert not re.search(r'<meta\b[^>]*http-equiv=["\']refresh', source, re.I), location
for route in ('services/macbook-repair-al-barsha.html', 'ar/services/macbook-repair-al-barsha.html', 'ar/services/iphone-device-care-al-barsha.html'):
    assert 'https://pzm.ae/' + route in locations
for language in ('', 'ar/'):
    source = (ROOT / language / 'services/macbook-care-al-barsha.html').read_text(encoding='utf-8')
    assert 'noindex,follow' in source and 'http-equiv="refresh"' in source
    assert 'https://pzm.ae/' + language + 'services/macbook-repair-al-barsha.html' in source
    assert 'https://pzm.ae/' + language + 'services/macbook-care-al-barsha.html' not in locations

homepage = (ROOT / 'index.html').read_text(encoding='utf-8')
for script in ('navbar', 'contact-loader'):
    deployed = re.search(r'<script[^>]*src="([^"]*/js/' + script + r'(?:-[0-9a-f]{8})?\.js)"', homepage)[1]
    assert (ROOT / f'js/{script}.js').read_bytes() == local_target(deployed, ROOT / 'index.html').read_bytes()
print('PASS: inventory parity (103 website listings,', len(items), 'merchant items with confirmed images), enquiry-only iPhone 18, channel links, assets, redirects, and', len(locations), 'sitemap targets')
