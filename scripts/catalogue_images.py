"""Select an official catalogue photograph by model and supplied finish.

No manufacturer permission is inferred from a public download URL. Source and
copyright records live beside the assets. Unidentified devices have no photo.
"""
from html import escape
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "images/catalogue/2026-12-11/catalogue.json"

# More specific models precede their smaller siblings.
MODELS = [
    (r"iphone\s*18\s*pro\s*max\b", "iphone-18-pro-max"),
    (r"iphone\s*18\s*pro\b", "iphone-18-pro"),
    (r"iphone\s*17\s*pro\s*max\b", "iphone-17-pro-max"),
    (r"iphone\s*17\s*pro\b", "iphone-17-pro"),
    (r"iphone\s*16\s*pro\s*max\b", "iphone-16-pro-max"),
    (r"iphone\s*16\s*pro\b", "iphone-16-pro"),
    (r"iphone\s*16\s*plus\b", "iphone-16-plus"),
    (r"iphone\s*15\s*pro\s*max\b", "iphone-15-pro-max"),
    (r"iphone\s*15\s*pro\b", "iphone-15-pro"),
    (r"iphone\s*14\s*pro\s*max\b", "iphone-14-pro-max"),
    (r"iphone\s*14\s*pro\b", "iphone-14-pro"),
    (r"iphone\s*14\s*plus\b", "iphone-14-plus"),
    (r"iphone\s*14\b(?!\s*(?:plus|pro))", "iphone-14"),
    (r"iphone\s*13\s*pro\s*max\b", "iphone-13-pro-max"),
    (r"iphone\s*13\s*pro\b", "iphone-13-pro"),
    (r"iphone\s*13\s*mini\b", "iphone-13-mini"),
    (r"iphone\s*12\s*pro\s*max\b", "iphone-12-pro-max"),
    (r"iphone\s*12\s*pro\b", "iphone-12-pro"),
    (r"iphone\s*11\b", "iphone-11"),
    (r"ipad\s*pro\b(?=.*\bm5\b)(?=.*\b13\s*(?:inch|inches)\b)", "ipad-pro-13-m5"),
    (r"ipad\s*pro\b(?=.*\bm5\b)(?=.*\b11\s*(?:inch|inches)\b)", "ipad-pro-11-m5"),
    (r"ipad\s*mini\s*6\b", "ipad-mini-6"),
    (r"ipad\s*9th\s*gen\b", "ipad-9"),
    (r"samsung\s*(?:galaxy\s*)?a56\b", "samsung-galaxy-a56-5g"),
    (r"samsung\s*(?:galaxy\s*)?a17\s*4g\b", "samsung-galaxy-a17-4g"),
    (r"samsung\s*(?:galaxy\s*)?a07\s*4g\b", "samsung-galaxy-a07-4g"),
    (r"samsung\s*(?:galaxy\s*)?a06\s*4g\b", "samsung-galaxy-a06-4g"),
    (r"samsung\s*(?:galaxy\s*)?xcover\s*7\b", "samsung-galaxy-xcover7"),
    (r"samsung\s*(?:galaxy\s*)?s24\s*(?:plus|\+)", "samsung-galaxy-s24-plus"),
    (r"samsung\s*(?:galaxy\s*)?s23\s*(?:plus|\+)", "samsung-galaxy-s23-plus"),
    (r"samsung\s*(?:galaxy\s*)?s22\b(?!\s*(?:plus|ultra|\+))", "samsung-galaxy-s22"),
    (r"samsung\s*(?:galaxy\s*)?z\s*flip\s*4\b", "samsung-galaxy-z-flip4"),
    (r"honor\s*x7e\b", "honor-x7e"),
    (r"google\s*(?:pixel\s*)?7\s*pro\b", "google-pixel-7-pro"),
    (r"jbl\s*partybox\s*520\b", "jbl-partybox-520"),
    (r"nintendo\s*switch\b(?!\s*(?:2|lite|oled))", "nintendo-switch"),
    (r"airpods?\s*max\s*2\b", "airpods-max-2"),
    (r"apple\s*watch\s*series\s*9\b", "apple-watch-series-9"),
    (r"apple\s*watch\s*series\s*8\b", "apple-watch-series-8"),
    (r"macbook\s*air\s*m1\s*2020\b", "macbook-air-m1-2020"),
    (r"nokia\s*(?:tab\s*)?t20\b", "nokia-t20"),
    (r"ps5\s*controller\b", "sony-dualsense"),
    (r"samsung\s*viewfinity\s*s7\b(?=.*\bs32d706eam\b)", "samsung-viewfinity-s7-s32d706eam"),
    (r"gaming\s*monitor\s*lg\b(?=.*\b45gr95qe-b\b)", "lg-45gr95qe-b"),
]
COLOURS = re.compile(r"\b(natural\s+titanium|desert(?:\s+titanium)?|burgundy|silver|black|white|orange|blue|pink|gold|gr[ae]y|green|purple|midnight|graphite)\b", re.I)
ALIASES = {
    "cosmic-orange": {"orange"}, "deep-blue": {"blue"},
    "black-titanium": {"black"}, "white-titanium": {"white"},
    "desert-titanium": {"desert", "desert titanium"},
    "blue-titanium": {"blue"}, "natural-titanium": {"natural titanium"},
    "space-black": {"black"}, "sierra-blue": {"blue"},
    "pacific-blue": {"blue"}, "space-gray": {"grey", "gray"},
    "awesome-graphite": {"graphite", "black"}, "onyx-black": {"black"},
    "phantom-black": {"black"}, "midnight-black": {"black", "midnight"},
}


def select_image(name):
    """Return (asset or None, supplied colour or None); never guess a finish."""
    model = next((key for pattern, key in MODELS if re.search(r"^" + pattern, name, re.I)), None)
    match = COLOURS.search(name)
    colour = match[0].lower() if match else None
    if model is None:
        return None, colour
    assets = json.loads(REGISTRY.read_text(encoding="utf-8"))["assets"]
    candidates = [a for a in assets if a["model"] == model and a.get("visually_checked")]
    if colour:
        candidates = [a for a in candidates if colour in {a["color"].replace("-", " ")} | ALIASES.get(a["color"], set())]
    return next(iter(candidates), None), colour


def image_markup(name, condition, lang="en"):
    asset, colour = select_image(name)
    if asset is None:
        text = "اطلب صور الجهاز" if lang == "ar" else "Ask for device photos"
        return '<span class="item-photo-pending">' + text + '</span>', ""
    used = condition != "new"
    alt = ("صورة مرجعية: " if lang == "ar" else "Catalogue reference: ") + asset["model"].replace("-", " ") + " — " + asset["color"].replace("-", " ")
    width, height = asset["dimensions"]
    left, top, subject_width, subject_height = asset.get("display_bounds", [0, 0, width, height])
    framing = (
        f"--photo-ratio:{subject_width / subject_height:.6f};"
        f"--image-width:{100 * width / subject_width:.6f}%;"
        f"--image-left:{-100 * left / subject_width:.6f}%;"
        f"--image-top:{-100 * top / subject_height:.6f}%;"
    )
    photo = (
        '<span class="item-photo"><span class="item-photo-crop" style="' + framing + '">'
        f'<img src="{asset["path"]}" alt="{escape(alt, quote=True)}" class="item-thumb" width="{width}" height="{height}" loading="lazy" decoding="async">'
        '</span></span>'
    )
    notes = []
    if used:
        notes.append("صورة مرجعية — ليست للجهاز المعروض" if lang == "ar" else "Reference image — not the actual device")
    if colour is None:
        notes.append("اللون رهن التأكيد" if lang == "ar" else "Colour to be confirmed")
    note = f'<span class="item-image-note">{escape(" · ".join(notes))}</span>' if notes else ""
    return photo, note


def feed_image(name):
    """Only known model/finish combinations belong in the merchant feed."""
    asset, colour = select_image(name)
    if asset and colour and asset["color"] != "multiple" and min(asset["dimensions"]) >= 500:
        return asset["path"]
    return None
