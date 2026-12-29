#!/usr/bin/env python3
"""Notify IndexNow of changed canonical pages after a successful deployment."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

ORIGIN = "https://nesmachniy.ru/"
KEY_FILE = Path(__file__).resolve().parents[1] / "site" / "indexnow-key.txt"


def main() -> None:
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    key_url = ORIGIN + "indexnow-key.txt"
    with urlopen(key_url, timeout=20) as response:
        if response.read().decode("utf-8").strip() != key:
            raise SystemExit("Live IndexNow verification key does not match; deploy first.")
    payload = {
        "host": "nesmachniy.ru",
        "key": key,
        "keyLocation": key_url,
        "urlList": [ORIGIN, ORIGIN + "en/"],
    }
    request = Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    with urlopen(request, timeout=30) as response:
        print(f"IndexNow HTTP {response.status}: {response.read().decode('utf-8', errors='replace')}")
        if response.status not in (200, 202):
            raise SystemExit("IndexNow submission not confirmed")


if __name__ == "__main__":
    main()
