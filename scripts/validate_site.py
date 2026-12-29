#!/usr/bin/env python3
from __future__ import annotations

from html.parser import HTMLParser
import json
import re
from html import escape
from xml.etree import ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"


class Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.title_seen = False
        self.description_seen = False
        self.lang = ""
        self.canonical = None
        self.alternates = {}
        self.robots = None
        self.in_jsonld = False
        self.jsonld = ""
        self.h1_count = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html": self.lang = values.get("lang", "") or ""
        if values.get("id"): self.ids.add(values["id"] or "")
        if tag in {"a", "link"} and values.get("href"): self.links.append(values["href"] or "")
        if tag == "img" and values.get("src"): self.links.append(values["src"] or "")
        if tag == "meta" and values.get("name") == "description" and values.get("content"): self.description_seen = True
        if tag == "title": self.title_seen = True
        if tag == "h1": self.h1_count += 1
        if tag == "link" and values.get("rel") == "canonical": self.canonical = values.get("href")
        if tag == "link" and values.get("hreflang"): self.alternates[values["hreflang"]] = values.get("href")
        if tag == "meta" and values.get("name") == "robots": self.robots = values.get("content")
        if tag == "script" and values.get("type") == "application/ld+json": self.in_jsonld = True

    def handle_endtag(self, tag):
        if tag == "script": self.in_jsonld = False

    def handle_data(self, data):
        if self.in_jsonld: self.jsonld += data


def validate_page(path: Path, expected_lang: str) -> tuple[int, int]:
    parser = Collector()
    text = path.read_text(encoding="utf-8")
    parser.feed(text)
    failures: list[str] = []
    if not parser.title_seen: failures.append(f"{path}: missing title")
    if not parser.description_seen: failures.append(f"{path}: missing description")
    if parser.lang != expected_lang: failures.append(f"{path}: expected lang={expected_lang}")
    origin = "https://nesmachniy.ru/"
    canonical = origin if expected_lang == "ru" else origin + "en/"
    if parser.canonical != canonical: failures.append(f"{path}: wrong canonical")
    if parser.alternates != {"ru": origin, "en": origin + "en/", "x-default": origin}:
        failures.append(f"{path}: alternate language mismatch")
    if parser.h1_count != 1: failures.append(f"{path}: expected exactly one H1")
    if not parser.robots or "noindex" in parser.robots: failures.append(f"{path}: blocked or missing robots policy")
    try:
        schema = json.loads(parser.jsonld)
        person = schema["mainEntity"]
        if schema["@type"] != "ProfilePage" or schema["url"] != canonical or schema["inLanguage"] != expected_lang:
            failures.append(f"{path}: ProfilePage metadata mismatch")
        if person["@id"] != origin + "#person" or person["@type"] != "Person" or not person["sameAs"]:
            failures.append(f"{path}: missing stable person identity")
        visible_html = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.DOTALL)
        for skill in person["knowsAbout"]:
            if escape(skill) not in visible_html: failures.append(f"{path}: invisible skill {skill}")
    except (ValueError, KeyError, TypeError):
        failures.append(f"{path}: invalid profile JSON-LD")
    for link in parser.links:
        if link.startswith("#"):
            if link[1:] and link[1:] not in parser.ids: failures.append(f"{path}: missing anchor {link}")
            continue
        parsed = urlparse(link)
        if parsed.scheme in {"https", "mailto"}: continue
        if parsed.scheme:
            failures.append(f"{path}: unsupported scheme {link}")
            continue
        target = (path.parent / parsed.path).resolve()
        if parsed.path.endswith("/"): target = target / "index.html"
        if parsed.path and not target.exists(): failures.append(f"{path}: missing local target {link}")
    for token in ("localhost", "127.0.0.1", "http://"):
        if token in text: failures.append(f"{path}: forbidden marker {token}")
    if failures: raise SystemExit("\n".join(failures))
    return len(parser.links), len(parser.ids)


def main() -> None:
    required = [SITE / "index.html", SITE / "en" / "index.html", SITE / "style.css", SITE / "evidence.css", SITE / ".nojekyll", SITE / "robots.txt", SITE / "sitemap.xml", SITE / "llms.txt", SITE / "indexnow-key.txt", SITE / "profile.ru.md", SITE / "profile.en.md", SITE / "oauth" / "avito" / "callback" / "index.html"]
    missing = [str(p.relative_to(SITE)) for p in required if not p.exists()]
    if missing: raise SystemExit(f"Missing generated files: {missing}")
    ru = validate_page(SITE / "index.html", "ru")
    en = validate_page(SITE / "en" / "index.html", "en")
    origin = "https://nesmachniy.ru/"
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    sitemap = ET.parse(SITE / "sitemap.xml")
    urls = sitemap.findall("s:url", ns)
    expected = {"ru": origin, "en": origin + "en/", "x-default": origin}
    if {u.findtext("s:loc", namespaces=ns) for u in urls} != {origin, origin + "en/"}:
        raise SystemExit("Unexpected sitemap URLs")
    for u in urls:
        if {link.attrib["hreflang"]: link.attrib["href"] for link in u.findall("x:link", ns)} != expected:
            raise SystemExit("Invalid sitemap alternates")
    robots = (SITE / "robots.txt").read_text(encoding="utf-8")
    if "User-agent: *" not in robots or "Allow: /" not in robots or f"Sitemap: {origin}sitemap.xml" not in robots:
        raise SystemExit("Invalid robots.txt")
    key = (SITE / "indexnow-key.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[a-zA-Z0-9-]{8,128}", key):
        raise SystemExit("Invalid IndexNow public verification key")
    llms = (SITE / "llms.txt").read_text(encoding="utf-8")
    data = json.loads((ROOT / "portfolio.json").read_text(encoding="utf-8"))
    for locale, page in (("ru", SITE / "index.html"), ("en", SITE / "en" / "index.html")):
        markdown = (SITE / f"profile.{locale}.md").read_text(encoding="utf-8")
        profile = data["profile"]["ru"] if locale == "ru" else data["profile"]
        if origin + f"profile.{locale}.md" not in llms: raise SystemExit("Missing llms profile link")
        for item in profile["career_evidence"]:
            if item not in markdown: raise SystemExit("Markdown missing career evidence")
        for project in data["projects"]:
            anchor = f'case-{project["order"]}'
            if f'#{anchor})' not in markdown or f'id="{anchor}"' not in page.read_text(encoding="utf-8"):
                raise SystemExit(f"Markdown case link missing: {anchor}")
    callback = (SITE / "oauth" / "avito" / "callback" / "index.html").read_text(encoding="utf-8")
    if "Avito API" not in callback or "noindex,nofollow" not in callback: raise SystemExit("Avito callback page is invalid")
    print(f"Validated RU {ru[0]} links/{ru[1]} anchors and EN {en[0]} links/{en[1]} anchors")

if __name__ == "__main__": main()
