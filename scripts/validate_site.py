#!/usr/bin/env python3
from __future__ import annotations

from html.parser import HTMLParser
import json
import re
from html import escape
from xml.etree import ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse
import build_site
import research_site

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


def validate_page(path: Path, expected_lang: str, canonical: str, alternates: dict, case: dict | None = None, research: dict | None = None, listing: bool = False) -> tuple[int, int]:
    parser = Collector()
    text = path.read_text(encoding="utf-8")
    parser.feed(text)
    failures: list[str] = []
    if not parser.title_seen: failures.append(f"{path}: missing title")
    if not parser.description_seen: failures.append(f"{path}: missing description")
    if parser.lang != expected_lang: failures.append(f"{path}: expected lang={expected_lang}")
    origin = "https://nesmachniy.ru/"
    if parser.canonical != canonical: failures.append(f"{path}: wrong canonical")
    if parser.alternates != alternates:
        failures.append(f"{path}: alternate language mismatch")
    if parser.h1_count != 1: failures.append(f"{path}: expected exactly one H1")
    if not parser.robots or "noindex" in parser.robots: failures.append(f"{path}: blocked or missing robots policy")
    try:
        schema = json.loads(parser.jsonld)
        if schema["url"] != canonical or schema["inLanguage"] != expected_lang:
            failures.append(f"{path}: structured metadata mismatch")
        if research is not None:
            copy = research[expected_lang]
            if schema["@type"] != "TechArticle" or schema["author"]["@id"] != origin + "#person" or schema["mainEntityOfPage"] != canonical or schema["headline"] != copy["title"] or schema["description"] != copy["description"]:
                failures.append(f"{path}: invalid research article identity")
            if schema.get("citation") != [source["url"] for source in research["sources"]]:
                failures.append(f"{path}: invalid research citations")
            visible_html = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.DOTALL)
            fields = [copy["title"], copy["description"], copy["diagram"]["title"], copy["diagram"]["caption"]]
            for k, paragraphs in copy["sections"].items():
                fields += paragraphs
                if k not in parser.ids or f"#{k}" not in parser.links:
                    failures.append(f"{path}: research section not navigable: {k}")
            for table in copy.get("tables",{}).values():
                fields += table["headers"] + [cell for row in table["rows"] for cell in row]
            for lane in copy["diagram"]["lanes"]:
                fields += [lane["label"], *lane["nodes"]]
            for field in fields:
                if escape(field) not in visible_html: failures.append(f"{path}: missing research content")
            for source in research["sources"]:
                if source["url"] not in parser.links: failures.append(f"{path}: missing pinned research source")
        elif listing:
            if schema["@type"] != "CollectionPage" or schema["mainEntity"]["@type"] != "ItemList":
                failures.append(f"{path}: invalid catalog schema")
            for item in schema["mainEntity"]["itemListElement"]:
                if item["url"].removeprefix(origin.rstrip("/")) not in parser.links:
                    failures.append(f"{path}: invisible catalog item")
        elif case is None:
            person = schema["mainEntity"]
            if schema["@type"] != "ProfilePage" or person["@id"] != origin + "#person" or person["@type"] != "Person" or not person["sameAs"]:
                failures.append(f"{path}: missing stable person identity")
            visible_html = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.DOTALL)
            for skill in person["knowsAbout"]:
                if escape(skill) not in visible_html: failures.append(f"{path}: invisible skill {skill}")
        else:
            if schema["@type"] != "Article" or schema["author"]["@id"] != origin + "#person" or schema["mainEntityOfPage"] != canonical:
                failures.append(f"{path}: invalid Article identity")
            copy = case[expected_lang]
            if schema["headline"] != copy["title"] or schema["description"] != copy["description"]:
                failures.append(f"{path}: case SEO mismatch")
            if schema.get("articleSection") != [section["title"] for section in copy["sections"]]:
                failures.append(f"{path}: article sections do not match visible headings")
            visible_html = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.DOTALL)
            expanded = [text for section in copy["sections"] for text in [section["title"], *section["paragraphs"]]]
            diagram = copy["diagram"]
            diagram_text = [diagram["title"], diagram["caption"], *[text for lane in diagram["lanes"] for text in [lane["label"], *lane["nodes"]]]]
            for field in [copy["title"], copy["problem"], copy["evidence"], *copy["approach"], *expanded, *diagram_text]:
                if escape(field) not in visible_html: failures.append(f"{path}: missing visible case content")
            for section in copy["sections"]:
                if section["id"] not in parser.ids or f'#{section["id"]}' not in parser.links:
                    failures.append(f"{path}: missing navigable case section {section['id']}")
            for figure in case["figures"]:
                if escape(figure[expected_lang]) not in visible_html:
                    failures.append(f"{path}: missing localized source figure caption")
    except (ValueError, KeyError, TypeError):
        failures.append(f"{path}: invalid structured data")
    for link in parser.links:
        parsed = urlparse(link)
        if parsed.scheme == "mailto": continue
        if parsed.scheme == "https" and parsed.netloc != "nesmachniy.ru": continue
        if parsed.scheme not in {"", "https"} or (parsed.netloc and parsed.netloc != "nesmachniy.ru"):
            failures.append(f"{path}: unsupported link {link}")
            continue
        if parsed.scheme == "https" or parsed.path.startswith("/"):
            target = SITE / parsed.path.lstrip("/")
        elif not parsed.path:
            target = path
        else:
            target = path.parent / parsed.path
        target = target.resolve()
        if target.is_dir() or parsed.path.endswith("/"):
            target = target / "index.html"
        if not target.is_file() or not target.is_relative_to(SITE):
            failures.append(f"{path}: missing local target {link}")
            continue
        if parsed.fragment and target.suffix == ".html":
            anchor_parser = parser if target == path.resolve() else Collector()
            if anchor_parser is not parser:
                anchor_parser.feed(target.read_text(encoding="utf-8"))
            if parsed.fragment not in anchor_parser.ids:
                failures.append(f"{path}: missing anchor {link}")
    for token in ("localhost", "127.0.0.1", "http://"):
        if token in text: failures.append(f"{path}: forbidden marker {token}")
    if failures: raise SystemExit("\n".join(failures))
    return len(parser.links), len(parser.ids)


def main() -> None:
    required = [SITE / "index.html", SITE / "en" / "index.html", SITE / "style.css", SITE / "evidence.css", SITE / ".nojekyll", SITE / "robots.txt", SITE / "sitemap.xml", SITE / "llms.txt", SITE / "indexnow-key.txt", SITE / "profile.ru.md", SITE / "profile.en.md", SITE / "oauth" / "avito" / "callback" / "index.html"]
    missing = [str(p.relative_to(SITE)) for p in required if not p.exists()]
    if missing: raise SystemExit(f"Missing generated files: {missing}")
    origin = build_site.SITE_URL
    data = json.loads((ROOT / "portfolio.json").read_text(encoding="utf-8"))
    details = build_site.load_case_details(data)
    expected_root = {"ru": origin, "en": origin + "en/", "x-default": origin}
    ru = validate_page(SITE / "index.html", "ru", origin, expected_root)
    en = validate_page(SITE / "en" / "index.html", "en", origin + "en/", expected_root)
    expected_by_url = {origin: expected_root, origin + "en/": expected_root}
    for detail in details.values():
        alternates = build_site.case_alternates(detail)
        for locale in ("ru", "en"):
            canonical = alternates[locale]
            expected_by_url[canonical] = alternates
            path = SITE / canonical.removeprefix(origin) / "index.html"
            validate_page(path, locale, canonical, alternates, case=detail)
    catalog = research_site.load_catalog()
    for suffix, entry in research_site.page_specs(catalog):
        alternates = research_site.pairs(suffix)
        for locale in ("ru", "en"):
            canonical = alternates[locale]
            expected_by_url[canonical] = alternates
            path = SITE / canonical.removeprefix(origin) / "index.html"
            validate_page(path, locale, canonical, alternates, research=entry, listing=entry is None)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    sitemap = ET.parse(SITE / "sitemap.xml")
    urls = sitemap.findall("s:url", ns)
    if len(urls) != len(expected_by_url) or {u.findtext("s:loc", namespaces=ns) for u in urls} != set(expected_by_url):
        raise SystemExit("Unexpected or duplicate sitemap URLs")
    for u in urls:
        canonical = u.findtext("s:loc", namespaces=ns)
        if {link.attrib["hreflang"]: link.attrib["href"] for link in u.findall("x:link", ns)} != expected_by_url[canonical]:
            raise SystemExit("Invalid sitemap alternates")
    robots = (SITE / "robots.txt").read_text(encoding="utf-8")
    if "User-agent: *" not in robots or "Allow: /" not in robots or f"Sitemap: {origin}sitemap.xml" not in robots:
        raise SystemExit("Invalid robots.txt")
    key = (SITE / "indexnow-key.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[a-zA-Z0-9-]{8,128}", key):
        raise SystemExit("Invalid IndexNow public verification key")
    llms = (SITE / "llms.txt").read_text(encoding="utf-8")
    for entry in catalog["studies"]:
        for lang in ("ru", "en"):
            if research_site.pairs(entry["slug"]+"/")[lang] not in llms: raise SystemExit("Missing research link in llms.txt")
    for locale, page in (("ru", SITE / "index.html"), ("en", SITE / "en" / "index.html")):
        markdown = (SITE / f"profile.{locale}.md").read_text(encoding="utf-8")
        if research_site.pairs()[locale] not in markdown or f'href="{research_site.base(locale)}"' not in page.read_text(encoding="utf-8"):
            raise SystemExit("Missing discoverable research archive")
        profile = data["profile"]["ru"] if locale == "ru" else data["profile"]
        if origin + f"profile.{locale}.md" not in llms: raise SystemExit("Missing llms profile link")
        for item in profile["career_evidence"]:
            if item not in markdown: raise SystemExit("Markdown missing career evidence")
        for project in data["projects"]:
            anchor = f'case-{project["order"]}'
            detail = details.get(project["order"])
            page_text = page.read_text(encoding="utf-8")
            if f'id="{anchor}"' not in page_text:
                raise SystemExit(f"Homepage case anchor missing: {anchor}")
            if detail:
                canonical = build_site.case_url(detail, locale)
                if canonical not in markdown or canonical not in llms or f'href="{build_site.case_relative_path(detail)}"' not in page_text:
                    raise SystemExit(f"Missing discoverable case link: {canonical}")
            elif f'#{anchor})' not in markdown:
                raise SystemExit(f"Markdown case link missing: {anchor}")
    callback = (SITE / "oauth" / "avito" / "callback" / "index.html").read_text(encoding="utf-8")
    if "Avito API" not in callback or "noindex,nofollow" not in callback: raise SystemExit("Avito callback page is invalid")
    print(f"Validated RU {ru[0]} links/{ru[1]} anchors, EN {en[0]} links/{en[1]} anchors and {2 * len(details)} localized cases and {2 * sum(1 for _ in research_site.page_specs(catalog))} research pages; sitemap: {len(expected_by_url)} URLs")

if __name__ == "__main__": main()

