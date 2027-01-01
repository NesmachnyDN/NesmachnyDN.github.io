#!/usr/bin/env python3
"""Notify IndexNow of canonical URLs only after verifying the deployed sitemap."""
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import build_site

ORIGIN = build_site.SITE_URL
KEY_FILE = Path(__file__).resolve().parents[1] / "site" / "indexnow-key.txt"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def sitemap_urls(xml: str) -> set[str]:
    return {element.text for element in ET.fromstring(xml).findall("s:url/s:loc", NS)}


def main() -> None:
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    key_url = ORIGIN + "indexnow-key.txt"
    data = json.loads(build_site.DATA_FILE.read_text(encoding="utf-8"))
    expected = sitemap_urls(build_site.build_sitemap(data))
    # Pages propagation may lag the deployment job; never submit a stale sitemap.
    for attempt in range(3):
        try:
            with urlopen(ORIGIN + "sitemap.xml", timeout=20) as response:
                live = sitemap_urls(response.read().decode("utf-8"))
            with urlopen(key_url, timeout=20) as response:
                key_matches = response.read().decode("utf-8").strip() == key
            if live == expected and key_matches:
                break
        except (OSError, ValueError, ET.ParseError):
            pass
        if attempt < 2:
            time.sleep(10)
    else:
        raise SystemExit("Live sitemap or verification key does not match the deployed build")
    payload = {
        "host": "nesmachniy.ru",
        "key": key,
        "keyLocation": key_url,
        "urlList": sorted(expected),
    }
    request = Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urlopen(request, timeout=30) as response:
        print(f"IndexNow HTTP {response.status}, {len(expected)} canonical URLs")
        if response.status not in (200, 202):
            raise SystemExit("IndexNow submission not confirmed")


if __name__ == "__main__":
    main()
