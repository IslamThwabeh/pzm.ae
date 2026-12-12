"""Measure empty catalogue-photo margins for CSS framing; never alter pixels."""
from math import ceil
from pathlib import Path
import json

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "images/catalogue/2026-12-11/catalogue.json"


def subject_bounds(image):
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    if alpha.getextrema()[0] < 250:
        mask = alpha.point(lambda value: 255 if value > 32 else 0)
    else:
        rgb = rgba.convert("RGB")
        corners = [rgb.getpixel(point) for point in (
            (0, 0), (rgb.width - 1, 0), (0, rgb.height - 1),
            (rgb.width - 1, rgb.height - 1),
        )]
        # Only trim opaque files whose exterior background is almost white.
        if any(min(pixel) < 238 for pixel in corners):
            return [0, 0, image.width, image.height]
        channels = ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white")).split()
        difference = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
        mask = difference.point(lambda value: 255 if value > 28 else 0)
    box = mask.getbbox()
    if not box:
        return [0, 0, image.width, image.height]
    left, top, right, bottom = box
    # Keep a margin around the measured subject, including gentle edge shadows.
    margin = ceil(max(right - left, bottom - top) * 0.025)
    left, top = max(0, left - margin), max(0, top - margin)
    right, bottom = min(image.width, right + margin), min(image.height, bottom + margin)
    return [left, top, right - left, bottom - top]


if __name__ == "__main__":
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for asset in registry["assets"]:
        with Image.open(ROOT / asset["path"].lstrip("/")) as photo:
            asset["display_bounds"] = subject_bounds(photo)
    registry["display_framing"] = "Measured subject bounds drive CSS framing only; image files and their original checksums are unchanged."
    REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Measured display framing for", len(registry["assets"]), "catalogue images; no images rewritten.")
