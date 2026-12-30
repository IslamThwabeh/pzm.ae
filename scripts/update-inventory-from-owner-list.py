from html import escape
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import quote
import re
import argparse
import xml.etree.ElementTree as ET
from catalogue_images import select_image, image_markup, feed_image

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description="Update bilingual inventory and merchant feed from an owner stock list.")
parser.add_argument("source", type=Path, help="Path to the owner stock list")
parser.add_argument("--enquiry-price", type=int, action="append", default=[], help="Unconfirmed source price to replace with an enquiry; may be repeated")
parser.add_argument("--price-correction", action="append", default=[], metavar="SOURCE=CORRECTED", help="Correct a typo in a source price; may be repeated")
args = parser.parse_args()
try:
    price_corrections = dict(tuple(map(int, pair.split("="))) for pair in args.price_correction)
    if any(source <= 0 or corrected <= 0 for source, corrected in price_corrections.items()):
        raise ValueError("Prices must be positive")
except (ValueError, TypeError):
    parser.error("Price corrections must use positive integers: SOURCE=CORRECTED")
SOURCE = args.source
WA = "https://wa.me/971528026677"
SITE = "https://pzm.ae"


def parse_sections(text):
    sections = {}
    current = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("*****"):
            current = line.strip("* ").strip()
            if current in ("Brand New IPHones & I PAD", "Brand New IPHones & IPAD"):
                current = "Brand New IPHones"
            sections[current] = []
        elif current:
            sections[current].append(line.removeprefix("-").strip())
    return sections


def split_price(raw):
    # Owner lists occasionally truncate AED to AE (for example, 2850AE).
    match = re.search(r"(?i)\b(\d+)\s*aed?\b", raw)
    if not match:
        return raw, None
    price = int(match.group(1))
    name = (raw[:match.start()] + raw[match.end():]).strip()
    return name, price


def clean_name(raw):
    raw = re.sub(r"(?i)\b(\d+)GBGB\b", r"\1GB", raw)
    raw = re.sub(r"(?i)\bBATTER(?=\s+\d+%)", "BATTERY", raw)
    name = re.sub(r"(?<!\d)00\d{5,}\b", " ", raw)
    name = re.sub(r"(?i)\bnever\s+fix(?:ed|befofe|beford|before)?\s*(?:before|befor|beford|befofe)?\b", " ", name)
    name = re.sub(r"(?i)\bnew battery\b", "new battery", name)
    name = re.sub(r"(?i)\bwith cd\b", "with disc drive", name)
    name = re.sub(r"(?i)\bwith dc\b", "with disc drive", name)
    name = re.sub(r"(?i)\bduel core\b", "dual core", name)
    name = re.sub(r"(?i)\bxeom\b", "Xeon", name)
    name = re.sub(r"(?i)\blenevo\b", "Lenovo", name)
    name = re.sub(r"(?i)\bph(i?)lps\b", "Philips", name)
    name = re.sub(r"(?i)\bmackbook\b", "MacBook", name)
    name = re.sub(r"(?i)\brayzen\b", "Ryzen", name)
    name = re.sub(r"(?i)\bglod\b", "Gold", name)
    name = re.sub(r"(?i)\borang\b", "ORANGE", name)
    name = re.sub(r"(?i)\bcycle\s+(\d+)\s+times?\b", r"(\1 cycles)", name)
    name = re.sub(r"(?i)\bapple\s*care\+\s+(\d{1,2})/([a-z]{3})/(\d{4})\b",
                  lambda m: f"AppleCare+ {m[1]} {m[2].title()} {m[3]}", name)
    # Preserve the existing offer titles when the stock sheet uses shorthand.
    name = re.sub(r"(?i)\bphysical sim\b", "physical SIM", name)
    name = re.sub(r"(?i)\bgc\s*/\s*bt\b", "GC / BT", name)
    name = re.sub(r"(?i)\bphyscal\b", "Physical", name)
    name = re.sub(r"(?i)\bopne box\b", "Open Box", name)
    name = re.sub(r"(?i)\bdisplay chaing\b", "display changed", name)
    name = re.sub(r"(?i)\b(?:ref|refubish|refurbish)\b", "refurbished", name)
    name = re.sub(r"(?i)\bwithbox\b", "with box", name)
    name = re.sub(r"(?i)\bfringer print\b", "fingerprint", name)
    name = re.sub(r"(?i)\bGUP\b", "GPU", name)
    name = re.sub(r"(?i)(\b\d+GB)\s+pcs\b", r"\1", name)
    name = re.sub(r"(?i)\biphones?\b", lambda m: "iPhone" if m.group(0).lower().startswith("iphone") else m.group(0), name)
    name = re.sub(r"\s*/\s*not for sale.*$", "", name, flags=re.I)
    name = re.sub(r"(?i)\b(\d+)\s*aed\b", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" -")
    return name


def brand_for(name):
    if re.match(r"(?i)^(?:Gaming PC\b|CORE i[3579]\b|INTEL Xeon CPU\b)", name):
        # CPU/GPU vendors do not establish a custom desktop's system brand.
        return None
    first = name.split()[0].strip("|")
    if first.lower() in ("iphone", "ipad", "apple", "airpod", "airpods", "macbook"):
        return "Apple"
    if first.lower() == "gaming":
        for token, brand in (("lenovo", "Lenovo"), ("inspiron", "Dell"), ("omen", "HP"), ("asus", "ASUS"), ("lg", "LG")):
            if token in name.lower():
                return brand
    mapping = {
        "IPHONE": "Apple", "iPhone": "Apple", "IPAD": "Apple", "APPLE": "Apple", "Apple": "Apple",
        "Airpod": "Apple", "AirPods": "Apple", "MacBook": "Apple", "MACKBOOK": "Apple",
        "SAMSUNG": "Samsung", "Samsung": "Samsung",
        "Honor": "Honor", "HONOR": "Honor",
        "Redmi": "Xiaomi", "NOTHING": "Nothing",
        "NINTENDO": "Nintendo", "Nintendo": "Nintendo",
        "PS5": "Sony", "PS4": "Sony", "XBOX": "Microsoft",
        "Lenovo": "Lenovo", "HP": "HP", "Dell": "Dell", "DELL": "Dell",
        "MICROSOFT": "Microsoft", "HUAWEI": "Huawei", "BVATE": "BVATE",
        "JBL": "JBL", "Gaming": "LG", "ASUS": "ASUS", "Philips": "Philips", "NVIDIA": "NVIDIA",
        "GOOGLE": "Google",
    }
    return mapping.get(first, first)


def image_for(name, new=False):
    asset, _ = select_image(name)
    return asset["path"] if asset else None


def item(name, price=None, condition="pre-owned", image=None, href="/services/buy-used.html"):
    return {
        "name": name,
        "price": price,
        "condition": condition,
        "image": image or image_for(name, condition == "new"),
        "href": href,
    }


def card(product, lang="en"):
    name = product["name"]
    price = product["price"]
    priced = price is not None
    price_text = f"{price:,} AED" if priced else ("Ask for today's price" if lang == "en" else "اسأل عن سعر اليوم")
    condition = "brand-new" if product["condition"] == "new" else "pre-owned"
    if priced:
        msg = f"Hi, I am interested in the {condition} {name} for {price:,} AED. (via pzm.ae)"
    else:
        msg = f"Hi, I am interested in {name}. Please send today's price, availability, warranty details and collection options. (via pzm.ae)"
    href = f"{WA}?text={quote(msg)}"
    price_class = ' class="item-price enquiry-price"' if not priced else ' class="item-price"'
    hint = "اضغط للاستفسار عبر واتساب" if lang == "ar" else "Tap to enquire on WhatsApp"
    photo, image_note = image_markup(name, product["condition"], lang)
    note_line = f"\n                        {image_note}" if image_note else ""
    return f'''                <a class="inventory-item" href="{href}" target="_blank" rel="noopener noreferrer">
                    {photo}
                    <div class="item-info">
                        <span class="item-name">{escape(name)}</span>{note_line}
                        <span class="item-whatsapp-hint">{hint}</span>
                    </div>
                    <span{price_class}>{price_text}</span>
                </a>'''


def replace_section(source, section_id, cards_html):
    pattern = re.compile(
        rf'(<section class="inventory-section" id="{re.escape(section_id)}">\s*<h2 class="inventory-category-title">.*?</h2>\s*<div class="inventory-list">)(.*?)(\s*</div>\s*</section>)',
        re.S,
    )
    updated, count = pattern.subn(lambda m: m.group(1) + "\n" + cards_html + "\n" + m.group(3).lstrip("\r\n"), source, count=1)
    if count != 1:
        raise ValueError(f"Missing inventory section: {section_id}")
    return updated


def normalize_item(raw, condition, href):
    # Owner confirmed the capacity of this specific unit on 18 December.
    name_part, price = split_price(raw)
    name = clean_name(name_part)
    if name == "iPhone 14 PRO 26GB BATTERY 78%" and price == 1750:
        name = "iPhone 14 PRO 256GB BATTERY 78%"
    if name.startswith("Gaming PC AMD Ryzen i5 7th GEN "):
        # Contradictory CPU wording in the 20 November owner list: omit it
        # as agreed by the owner; retain the supplied GPU/RAM.
        name = name.replace("AMD Ryzen i5 7th GEN ", "", 1)
    if re.match(r"(?i)^PS5\s+1\s+Controller\b", name) and price == 170:
        name = "PS5 Controller"
    if re.match(r"(?i)^GPU\s+RTX\s+3070\b", name):
        name = "NVIDIA GeForce RTX 3070 graphics card"
    if re.match(r"(?i)^SAMSUNG\s+Z\s+Flip\s+(?:4\s+)?48GB/256GB\b", name):
        # Best reading of the merged model/RAM, matching Samsung's official configuration.
        name = "Samsung Galaxy Z Flip4 8GB/256GB"
    if price in args.enquiry_price:
        price = None
    else:
        price = price_corrections.get(price, price)
    return item(name, price, condition, image_for(name, condition == "new"), href)


sections = parse_sections(SOURCE.read_text(encoding="utf-8"))

brand_iphones = []
for raw in sections["Brand New IPHones"]:
    product = normalize_item(raw, "new", "/services/brand-new.html")
    if re.match(r"(?i)^iPhone 18\b", product["name"]):
        # Owner policy: these models remain enquiry-only until stable prices are approved.
        product["price"] = None
    brand_iphones.append(product)
brand_samsung = [normalize_item(x, "new", "/services/brand-new.html") for x in sections["Brand New Samsung"]]
brand_gaming = [normalize_item(x, "new", "/services/brand-new.html") for x in sections["GAMING CONSOLE Brand New"]]
brand_speakers = [normalize_item(x, "new", "/services/brand-new.html") for x in sections["Brand New Speakers"]]
console_stock = sections["GAMING CONSOLE Preowned"]
component_stock = [raw for raw in console_stock if re.match(r"(?i)^GPU\b", raw)]

used_groups = {
    "phones": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned Phones"]],
    "laptops": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned LAPTOPS"] if "not for sale" not in x.lower()],
    "tablets": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned Tablets"]],
    "accessories": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned APPLE WATCH - & AIRPODS / Apple Pincel"]],
    "consoles": [normalize_item(x, "used", "/services/buy-used.html") for x in console_stock if x not in component_stock],
    "gaming": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned PC/ Gaming PC"] + component_stock],
    "monitors": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["Preowned MONITOR"]],
    "all-in-one": [normalize_item(x, "used", "/services/buy-used.html") for x in sections["All in One PC"]],
}

brand_groups = {
    "iphone": brand_iphones,
    "samsung": brand_samsung,
    "gaming": brand_gaming,
    "speakers": brand_speakers,
}

for rel in ("services/brand-new.html", "ar/services/brand-new.html"):
    path = ROOT / rel
    source = path.read_text(encoding="utf-8")
    has_ipad = any(re.match(r"(?i)^ipad\b", p["name"]) for p in brand_iphones)
    for phones, both in (("Brand New iPhones", "Brand New iPhones &amp; iPads"),
                         ("هواتف iPhone جديدة", "هواتف iPhone وأجهزة iPad جديدة")):
        old, new = (phones, both) if has_ipad else (both, phones)
        source = source.replace(f'category-title">{old}</h2>', f'category-title">{new}</h2>')
    for section_id, products in brand_groups.items():
        source = replace_section(source, section_id, "\n".join(card(p, "ar" if rel.startswith("ar/") else "en") for p in products))
    path.write_text(source, encoding="utf-8", newline="\n")

for rel in ("services/buy-used.html", "ar/services/buy-used.html"):
    path = ROOT / rel
    source = path.read_text(encoding="utf-8")
    labels = (
        (("href=\"#gaming\">كمبيوتر مكتبي</a>", "href=\"#gaming\">كمبيوتر وقطع</a>"),
         ("class=\"inventory-category-title\">كمبيوتر مكتبي مستعمل</h2>", "class=\"inventory-category-title\">كمبيوتر مكتبي وقطع مستعملة</h2>"),
         ('"name": "أجهزة كمبيوتر مكتبية مستعملة",', '"name": "أجهزة كمبيوتر مكتبية وقطع مستعملة",'))
        if rel.startswith("ar/") else
        (("href=\"#gaming\">Desktop PCs</a>", "href=\"#gaming\">PCs &amp; components</a>"),
         ("class=\"inventory-category-title\">Pre-Owned Desktop PCs</h2>", "class=\"inventory-category-title\">Pre-Owned Desktop PCs &amp; Components</h2>"),
         ('"name": "Used PCs",', '"name": "Used PCs and Components",'))
    )
    for old, new in labels:
        source = source.replace(old, new)
    for section_id, products in used_groups.items():
        source = replace_section(source, section_id, "\n".join(card(p, "ar" if rel.startswith("ar/") else "en") for p in products))
    path.write_text(source, encoding="utf-8", newline="\n")

priced_products = [p for group in (*brand_groups.values(), *used_groups.values()) for p in group if p["price"] is not None]
feed_products = [p for p in priced_products if feed_image(p["name"])]

ET.register_namespace("g", "http://base.google.com/ns/1.0")
# Retained offers must keep their Merchant Center IDs when other stock is removed.
feed_path = ROOT / "product-feed.xml"
existing_ids = defaultdict(deque)
reserved_ids = set()
if feed_path.exists():
    for offer in ET.parse(feed_path).getroot().findall("channel/item"):
        fields = {node.tag.rsplit("}", 1)[-1]: node.text for node in offer}
        title = re.sub(r"\bBATTER(?=\s+\d+%)", "BATTERY", fields["title"])
        existing_ids[(title, fields["condition"])].append(fields["id"])
        reserved_ids.add(fields["id"])
rss = ET.Element("rss", {"version": "2.0"})
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = "P Z M Computers & Mobile Phones - Sell New Used PC Build Inventory"
ET.SubElement(channel, "link").text = SITE + "/"
ET.SubElement(channel, "description").text = "Current new and pre-owned device inventory in Al Barsha, Dubai; confirm availability before visiting."

def slugify(value):
    value = re.sub(r"[^a-z0-9]+", "-", value.lower())
    return value.strip("-")[:80]

for idx, p in enumerate(priced_products, 1):
    # Image eligibility and stock removals must not renumber retained offers.
    if not feed_image(p["name"]):
        continue
    node = ET.SubElement(channel, "item")
    cond = "new" if p["condition"] == "new" else "used"
    prefix = "Brand-new" if cond == "new" else "Pre-owned"
    previous = existing_ids[(p["name"], cond)]
    if previous:
        offer_id = previous.popleft()
    else:
        sequence = idx
        offer_id = f"{slugify(p['name'])}-{sequence}-{cond}"
        while offer_id in reserved_ids:
            sequence += 1
            offer_id = f"{slugify(p['name'])}-{sequence}-{cond}"
        reserved_ids.add(offer_id)
    ET.SubElement(node, "{http://base.google.com/ns/1.0}id").text = offer_id
    ET.SubElement(node, "{http://base.google.com/ns/1.0}title").text = p["name"]
    description = f"{prefix} {p['name']} available from our Al Barsha store. Confirm current stock before visiting."
    if cond == "used":
        description += " Catalogue reference image shows the model when new, not the actual pre-owned unit."
    ET.SubElement(node, "{http://base.google.com/ns/1.0}description").text = description
    ET.SubElement(node, "{http://base.google.com/ns/1.0}link").text = SITE + p["href"]
    image = SITE + feed_image(p["name"])
    ET.SubElement(node, "{http://base.google.com/ns/1.0}image_link").text = image
    ET.SubElement(node, "{http://base.google.com/ns/1.0}availability").text = "in_stock"
    ET.SubElement(node, "{http://base.google.com/ns/1.0}price").text = f"{p['price']:.2f} AED"
    ET.SubElement(node, "{http://base.google.com/ns/1.0}condition").text = cond
    brand = brand_for(p["name"])
    if brand:
        ET.SubElement(node, "{http://base.google.com/ns/1.0}brand").text = brand
    ET.SubElement(node, "{http://base.google.com/ns/1.0}identifier_exists").text = "false"

tree = ET.ElementTree(rss)
ET.indent(tree, space="  ")
(ROOT / "product-feed.xml").write_bytes(ET.tostring(rss, encoding="UTF-8", xml_declaration=True))

print("brand-new website items:", sum(len(v) for v in brand_groups.values()))
print("used website items:", sum(len(v) for v in used_groups.values()))
print("merchant feed items:", len(feed_products))
