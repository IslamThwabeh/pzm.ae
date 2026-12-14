"""Publish an IndexNow proof file and notify only changes to pzm.ae sitemap pages."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

HOST = "pzm.ae"
ROOT = f"https://{HOST}/"


def pages(xml):
    result = {}
    for loc in ElementTree.fromstring(xml).findall("{*}url/{*}loc"):
        url = loc.text or ""
        path = url.removeprefix(ROOT)
        if not url.startswith(ROOT) or not re.fullmatch(r"[\w./-]*", path) or ".." in path or path.startswith("/"):
            raise ValueError("Unexpected URL in sitemap")
        result[url] = path + ("index.html" if url.endswith("/") else "")
    if not result:
        raise ValueError("Empty sitemap")
    return result


def changed_urls(before, after, paths):
    # Include retired URLs from the prior sitemap, never aliases or non-page files.
    return sorted((before.keys() ^ after.keys()) |
                  {url for url, path in after.items() if path in paths})


def changes(base):
    if not re.fullmatch(r"[0-9a-f]{40}", base) or not base.strip("0"):
        raise ValueError("A previous commit is required")
    old = subprocess.check_output(["git", "show", base + ":sitemap.xml"])
    diff = subprocess.check_output(["git", "diff", "--no-renames", "--name-only",
                                    "-z", base, "HEAD", "--"], text=True)
    return changed_urls(pages(old), pages(Path("sitemap.xml").read_bytes()), set(diff.split("\0")))


def notify(key, urls):
    proof = ROOT + key + ".txt"
    for attempt in range(6):
        try:
            with urlopen(proof, timeout=12) as response:
                if response.url == proof and response.read(256).strip() == key.encode():
                    break
        except URLError:
            pass
        if attempt < 5:
            time.sleep(10)
    else:
        raise RuntimeError("Live IndexNow verification file unavailable")
    body = json.dumps(dict(host=HOST, key=key, keyLocation=proof, urlList=urls)).encode()
    request = Request("https://api.indexnow.org/indexnow", data=body,
                      headers={"Content-Type": "application/json; charset=utf-8",
                               "User-Agent": "pzm.ae Pages publisher"})
    with urlopen(request, timeout=30) as response:
        if response.status not in (200, 202):
            raise RuntimeError(f"Unexpected IndexNow status {response.status}")
        print(f"IndexNow received {len(urls)} URL changes (HTTP {response.status})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "submit", "preview"])
    parser.add_argument("--base")
    args = parser.parse_args()
    if args.action != "prepare":
        urls = changes(args.base or "")
        print(f"{len(urls)} changed sitemap URLs")
        if args.action == "preview" or not urls:
            return
    key = os.environ.get("INDEXNOW_KEY", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key):
        raise ValueError("Missing or invalid IndexNow verification key")
    if args.action == "prepare":
        Path(key + ".txt").write_bytes(key.encode())
    else:
        notify(key, urls)


if __name__ == "__main__":
    main()
