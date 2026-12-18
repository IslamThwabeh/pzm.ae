"""Refresh catalogue photography without changing stock names, prices or IDs."""
from collections import Counter
from datetime import date
from html import unescape
from pathlib import Path
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET

from catalogue_images import ROOT, feed_image, image_markup, select_image

CARD = re.compile(r'<a class="inventory-item"[\s\S]*?</a>')
parser = argparse.ArgumentParser()
parser.add_argument("--date", type=date.fromisoformat, default=date.today())
review_date = parser.parse_args().date.isoformat()
report = {"date": review_date, "pages": {}, "pending": []}

for language in ("", "ar/"):
    lang = "ar" if language else "en"
    for kind in ("brand-new", "buy-used"):
        path = ROOT / language / f"services/{kind}.html"
        source = path.read_text(encoding="utf-8")
        counts = Counter()

        def update(match):
            card = match[0]
            name = unescape(re.search(r'<span class="item-name">(.*?)</span>', card)[1])
            photo, note = image_markup(name, "new" if kind == "brand-new" else "used", lang)
            card = re.sub(
                r'^(<a\b[^>]*>)[\s\S]*?(?=\s*<div class="item-info">)',
                lambda m: m[1] + "\n                    " + photo,
                card, count=1,
            )
            card = re.sub(r'\s*<span class="item-image-note">.*?</span>', "", card)
            if note:
                card = re.sub(r'(<span class="item-name">.*?</span>)', lambda m: m[0] + "\n                        " + note, card, count=1)
            asset, colour = select_image(name)
            counts["with_photo" if asset else "pending_photo"] += 1
            if asset and not colour:
                counts["colour_to_be_confirmed"] += 1
            if not language and not asset:
                report["pending"].append({"page": kind, "name": name, "reason": "Exact model/finish needs confirmation or an official photograph has not yet been located."})
            return re.sub(r'(?m)^[ \t]+\n', '', card)

        source = CARD.sub(update, source)
        if kind == "buy-used":
            text = (
                "الصور المرجعية تُظهر الأجهزة وهي جديدة، وليست صوراً للأجهزة المستعملة المعروضة. قد تختلف الحالة وآثار الاستخدام والإكسسوارات. اطلب صور الجهاز الفعلي قبل الشراء."
                if lang == "ar" else
                "Reference images show the devices when new, not the pre-owned units offered for sale. Condition, wear and included accessories may differ. Ask for photos of the actual device before buying."
            )
            notice = '<p class="inventory-image-disclosure">' + text + '</p>'
            if 'class="inventory-image-disclosure"' in source:
                source = re.sub(r'<p class="inventory-image-disclosure">.*?</p>', lambda _: notice, source, count=1)
            else:
                source = source.replace('<nav class="inventory-shortcuts"', notice + '<nav class="inventory-shortcuts"', 1)
        source = re.sub(r'/assets/[^"\s]+/css/inventory-[a-f0-9]+\.css', '/css/inventory.css', source)
        path.write_text(source, encoding="utf-8", newline="\n")
        report["pages"][language + kind] = dict(counts)

# Keep uncertain model/colour references out of product ads and free listings.
# Preserve existing offer IDs, titles, prices and condition for retained entries.
google = "http://base.google.com/ns/1.0"
ET.register_namespace("g", google)
feed = ROOT / "product-feed.xml"
tree = ET.parse(feed)
channel = tree.getroot().find("channel")
held = []
for item in list(channel.findall("item")):
    name = item.find(f"{{{google}}}title").text
    image = feed_image(name)
    if image is None:
        held.append({"id": item.find(f"{{{google}}}id").text, "name": name})
        channel.remove(item)
        continue
    item.find(f"{{{google}}}image_link").text = "https://pzm.ae" + image
    if item.find(f"{{{google}}}condition").text == "used":
        desc = item.find(f"{{{google}}}description")
        notice = " Catalogue reference image shows the model when new, not the actual pre-owned unit."
        if notice not in desc.text:
            desc.text += notice
ET.indent(tree, space="  ")
feed.write_bytes(ET.tostring(tree.getroot(), encoding="UTF-8", xml_declaration=True))

# CSS is deployed through a new content-hashed copy; do not modify an old hash.
css = ROOT / "css/inventory.css"
digest = hashlib.sha256(css.read_bytes()).hexdigest()[:8]
ref = f"/assets/v20261212/css/inventory-{digest}.css"
hashed = ROOT / ref.lstrip("/")
hashed.parent.mkdir(parents=True, exist_ok=True)
hashed.write_bytes(css.read_bytes())
manifest_path = ROOT / "assets/v20261212/asset-manifest.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
manifest["css/inventory.css"] = ref
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
for language in ("", "ar/"):
    for kind in ("brand-new", "buy-used"):
        path = ROOT / language / f"services/{kind}.html"
        source = path.read_text(encoding="utf-8").replace('href="/css/inventory.css"', f'href="{ref}"')
        path.write_text(source, encoding="utf-8", newline="\n")

audit = ROOT / "ops/catalogue-images"
audit.mkdir(parents=True, exist_ok=True)
held_path = audit / "merchant-images-pending.json"
# Derive the queue from current stock, so removed stock never remains pending.
held = []
for kind, condition in (("brand-new", "new"), ("buy-used", "used")):
    source = (ROOT / f"services/{kind}.html").read_text(encoding="utf-8")
    for card in CARD.findall(source):
        name = unescape(re.search(r'<span class="item-name">(.*?)</span>', card)[1])
        price = re.search(r'<span class="item-price(?: enquiry-price)?">(.*?)</span>', card)[1]
        if price.endswith(" AED") and not feed_image(name):
            held.append({"name": name, "condition": condition, "price": price, "reason": "Exact model/colour image not confirmed, or image below merchant minimum dimensions."})
held_path.write_text(json.dumps(held, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
report["merchant_items"] = len(channel.findall("item"))
report["merchant_images_pending"] = len(held)
(audit / f"{review_date}-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report["pages"]))
print("Merchant items:", report["merchant_items"], "; held for exact images:", len(held))
