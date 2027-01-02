#!/usr/bin/env python3
from __future__ import annotations

import html
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote, urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_site
DATA_FILE = ROOT / "portfolio.json"
CASE_DETAILS_FILE = ROOT / "case-details.json"
CASE_SECTION_IDS = ("context", "architecture", "tradeoffs", "validation")
STYLE_FILE = ROOT / "site" / "style.css"
EVIDENCE_STYLE_FILE = ROOT / "site" / "evidence.css"
ASSET_DIR = ROOT / "site" / "assets"
OUTPUT_DIR = ROOT / "_site"
SITE_URL = "https://nesmachniy.ru/"
PERSON_ID = SITE_URL + "#person"
PROFILE_FIELDS = ("seo_title", "seo_description", "job_title", "location", "career_heading", "career_intro", "role_focus", "career_evidence", "career_skills", "work_format")

UI = {
    "en": {
        "lang": "en", "locale": "en_US", "skip": "Skip to content", "nav_selected": "Projects", "nav_all": "All projects", "nav_focus": "Expertise", "nav_contact": "Contact",
        "portfolio": "Enterprise & Solution Architecture", "view": "View projects", "overview": "Profile", "cases": "portfolio cases", "selected_works": "featured cases", "tracks": "expertise areas", "core": "Core expertise",
        "selected": "Featured projects", "selected_title": "Selected architecture work", "selected_lead": "Enterprise architecture, solution architecture, integration, governance and AI-assisted engineering.",
        "all": "Portfolio", "all_title": "All portfolio cases", "track": "Architecture area",
        "discipline": "Expertise", "focus_title": "Architecture focus",
        "contact": "Contact", "links": "Professional profiles", "setka": "Setka", "explore": "View project", "badge": "Featured", "footer": "Enterprise & Solution Architecture · Integration · Architecture Governance", "aria_nav": "Primary navigation", "aria_top": "Back to top", "aria_overview": "Profile overview", "aria_open": "Open"
    },
    "ru": {
        "lang": "ru", "locale": "ru_RU", "skip": "Перейти к содержимому", "nav_selected": "Проекты", "nav_all": "Все проекты", "nav_focus": "Экспертиза", "nav_contact": "Контакты",
        "portfolio": "Корпоративная архитектура и архитектура решений", "view": "Смотреть проекты", "overview": "Профиль", "cases": "кейсов в портфолио", "selected_works": "избранных кейсов", "tracks": "областей экспертизы", "core": "Ключевая экспертиза",
        "selected": "Ключевые проекты", "selected_title": "Избранные архитектурные кейсы", "selected_lead": "Корпоративная архитектура, архитектура решений, интеграция, архитектурное управление и разработка с применением ИИ.",
        "all": "Портфолио", "all_title": "Все кейсы портфолио", "track": "Направление",
        "discipline": "Экспертиза", "focus_title": "Профессиональный фокус",
        "contact": "Контакты", "links": "Профессиональные профили", "setka": "Сетка", "explore": "Открыть проект", "badge": "Ключевой проект", "footer": "Корпоративная архитектура · Архитектура решений · Интеграция · Architecture Governance", "aria_nav": "Основная навигация", "aria_top": "Наверх", "aria_overview": "Профиль", "aria_open": "Открыть"
    }
}
PROOF_ACCESS = {
    "en": {
        "public-artifact": "Public artifact",
        "runnable-public": "Runnable public implementation",
        "live-demo-on-request": "Live demo on request",
    },
    "ru": {
        "public-artifact": "Публичный артефакт",
        "runnable-public": "Работающая публичная реализация",
        "live-demo-on-request": "Демонстрация вживую",
    },
}

PROOF_ORIGIN = {
    "en": {
        "sanitized-real-world": "Sanitized real-world case",
        "practice-derived": "Practice-derived synthetic case",
        "independent-portfolio": "Independent portfolio project",
        "course-project": "Independent course project",
        "hackathon-project": "Time-boxed AI hackathon project",
        "personal-system": "Personal operational system",
    },
    "ru": {
        "sanitized-real-world": "Анонимизированный реальный кейс",
        "practice-derived": "Синтетический кейс на основе практики",
        "independent-portfolio": "Самостоятельный проект для портфолио",
        "course-project": "Самостоятельный учебный проект",
        "hackathon-project": "Проект AI-хакатона с ограничением по времени",
        "personal-system": "Личная рабочая система",
    },
}



def fail(message: str) -> None:
    raise ValueError(message)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def asset_version(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def validate_url(value: str, field: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        fail(f"{field} must be an absolute HTTPS URL")


def validate_local_asset(value: str, field: str) -> None:
    if not value.startswith("./assets/") or ".." in value or not (ROOT / "site" / value.removeprefix("./")).is_file():
        fail(f"{field} must reference an existing ./assets/ file")


def validate(data: dict) -> None:
    profile = data.get("profile", {})
    for field in ("name", "headline", "summary", "email", "github", "linkedin", "setka", "avatar", "ru"):
        if field not in profile:
            fail(f"profile.{field} is required")
    for field in ("github", "linkedin", "setka", "avatar"):
        validate_url(profile[field], f"profile.{field}")
    for field in ("name", "headline", "summary"):
        if not profile["ru"].get(field):
            fail(f"profile.ru.{field} is required")
    for localized in (profile, profile["ru"]):
        for field in PROFILE_FIELDS:
            if not localized.get(field):
                fail(f"profile.{field} is required in both languages")
        for field in ("career_evidence", "career_skills"):
            if not isinstance(localized[field], list) or not all(isinstance(item, str) and item.strip() for item in localized[field]):
                fail(f"profile.{field} must be a non-empty list of text")
    focus = data.get("focus", [])
    if not focus or set(data.get("focus_details", {})) != set(focus) or set(data.get("focus_ru", {})) != set(focus):
        fail("focus localization must exactly match focus values")
    if len(data.get("core", [])) != len(data.get("core_ru", [])):
        fail("core_ru must match core length")
    projects = data.get("projects", [])
    if not projects:
        fail("projects must be non-empty")
    orders: set[int] = set()
    leads = 0
    for index, project in enumerate(projects):
        for field in ("title", "category", "featured", "order", "summary", "tags", "ru", "proof"):
            if field not in project:
                fail(f"projects[{index}].{field} is required")
        if project["order"] in orders:
            fail("project order values must be unique")
        orders.add(project["order"])
        if project.get("url"):
            validate_url(project["url"], f"projects[{index}].url")
        proof = project["proof"]
        if not isinstance(proof, dict) or proof.get("access") not in PROOF_ACCESS["en"] or proof.get("origin") not in PROOF_ORIGIN["en"]:
            fail(f"projects[{index}].proof must use supported access and origin values")
        for field in ("title", "category", "summary", "tags"):
            if not project["ru"].get(field):
                fail(f"projects[{index}].ru.{field} is required")
        if project.get("lead"):
            leads += 1
            if not project["featured"]:
                fail("lead project must be featured")
        if project["featured"]:
            if not project.get("cover") or not project.get("cover_alt") or not project["ru"].get("cover_alt"):
                fail("featured projects require localized cover metadata")
            validate_local_asset(project["cover"], f"projects[{index}].cover")
        for evidence in project.get("evidence", []):
            validate_url(evidence["url"], "evidence.url")
    if leads > 1:
        fail("at most one project may be lead")
    load_case_details(data)


def load_case_details(data: dict) -> dict[int, dict]:
    """Curated case narratives are independent of synchronized portfolio facts."""
    raw = json.loads(CASE_DETAILS_FILE.read_text(encoding="utf-8"))
    details = {int(order): detail for order, detail in raw.items()}
    projects = {project["order"]: project for project in data["projects"]}
    slugs = set()
    for order, detail in details.items():
        slug = detail.get("slug", "")
        if order not in projects or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in slugs:
            fail(f"Invalid or duplicate case identity: {order} / {slug}")
        slugs.add(slug)
        for locale in ("ru", "en"):
            localized = detail.get(locale, {})
            for field in ("title", "description", "problem", "evidence"):
                if not isinstance(localized.get(field), str) or not localized[field].strip():
                    fail(f"Case {order}: missing {locale}.{field}")
            approach = localized.get("approach")
            if not isinstance(approach, list) or len(approach) < 2 or not all(isinstance(item, str) and item.strip() for item in approach):
                fail(f"Case {order}: incomplete {locale}.approach")
            sections = localized.get("sections", [])
            if not isinstance(sections, list) or [s.get("id") for s in sections] != list(CASE_SECTION_IDS):
                fail(f"Case {order}: {locale} requires context, architecture, trade-offs and validation sections")
            for section in sections:
                paragraphs = section.get("paragraphs")
                if not section.get("title", "").strip() or not isinstance(paragraphs, list) or len(paragraphs) < 2 or not all(isinstance(p, str) and p.strip() for p in paragraphs):
                    fail(f"Case {order}: incomplete {locale}.{section['id']}")
            diagram = localized.get("diagram", {})
            lanes = diagram.get("lanes", [])
            if not diagram.get("title", "").strip() or not diagram.get("caption", "").strip() or not isinstance(lanes, list) or len(lanes) < 2:
                fail(f"Case {order}: missing {locale} architecture overview")
            for lane in lanes:
                nodes = lane.get("nodes", [])
                if not lane.get("label", "").strip() or not isinstance(nodes, list) or len(nodes) < 2 or not all(isinstance(n, str) and n.strip() for n in nodes):
                    fail(f"Case {order}: incomplete {locale} architecture lane")
        for field in ("sources", "figures"):
            artifacts = detail.get(field)
            if not isinstance(artifacts, list):
                fail(f"Case {order}: {field} must be a list")
            paths = [item.get("path", "") for item in artifacts]
            if len(set(paths)) != len(paths):
                fail(f"Case {order}: duplicate {field} path")
            for item in artifacts:
                path = item.get("path", "")
                # Only repo-relative files (no arbitrary external URLs or traversal).
                if not re.fullmatch(r"[A-Za-z0-9_./-]+", path) or path.startswith("/") or any(part in {"", ".", ".."} for part in path.split("/")):
                    fail(f"Case {order}: invalid artifact path {path!r}")
                if not all(isinstance(item.get(lang), str) and item[lang].strip() for lang in ("ru", "en")):
                    fail(f"Case {order}: missing localized label for {path}")
                if field == "figures" and not path.lower().endswith((".svg", ".png", ".jpg", ".jpeg", ".webp")):
                    fail(f"Case {order}: expected image asset for {path}")
        repo = projects[order].get("url")
        if repo:
            if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[A-Za-z0-9_.-]+", detail.get("source_ref", "")) or not detail["sources"]:
                fail(f"Case {order}: expected specific public repository sources")
        elif detail["sources"] or detail["figures"] or detail.get("source_ref"):
            fail(f"Case {order}: private demo must not expose repository artifacts")
        related = detail.get("related", [])
        if not isinstance(related, list) or len(set(related)) != len(related) or any(other == order or other not in details for other in related):
            fail(f"Case {order}: invalid related case links")
    return details


def case_relative_path(detail: dict) -> str:
    return f'cases/{detail["slug"]}/'


def case_url(detail: dict, locale: str) -> str:
    return SITE_URL + ("en/" if locale == "en" else "") + case_relative_path(detail)


def case_alternates(detail: dict) -> dict:
    return {"ru": case_url(detail, "ru"), "en": case_url(detail, "en"), "x-default": case_url(detail, "ru")}


def localized_profile(data: dict, locale: str) -> dict:
    profile = dict(data["profile"])
    if locale == "ru":
        profile.update(profile["ru"])
    return profile


def localized_project(project: dict, locale: str) -> dict:
    result = dict(project)
    if locale == "ru":
        result.update(project["ru"])
    return result


def render_tags(tags: list[str]) -> str:
    return "".join(f'<span class="tag">{esc(tag)}</span>' for tag in tags)


def render_proof(project: dict, locale: str) -> str:
    proof = project["proof"]
    access = PROOF_ACCESS[locale][proof["access"]]
    origin = PROOF_ORIGIN[locale][proof["origin"]]
    aria_label = "Доказательность и происхождение" if locale == "ru" else "Evidence and provenance"
    return (
        f'<div class="proof-badges" aria-label="{aria_label}">'
        f'<span class="proof-badge access">{esc(access)}</span> '
        f'<span class="proof-badge origin">{esc(origin)}</span>'
        '</div>'
    )


def render_card(project: dict, ui: dict, asset_prefix: str, locale: str, details: dict | None = None) -> str:
    classes = ["project-card", "featured-card"]
    if project.get("lead"):
        classes.append("featured-lead")
    cover = project["cover"].replace("./", asset_prefix, 1)
    repo_url = project.get("url")
    detail = (details or {}).get(project["order"])
    url = case_relative_path(detail) if detail else repo_url
    if url:
        cover_html = (
            f'<a class="project-cover" href="{esc(url)}" aria-label="{ui["aria_open"]} {esc(project["title"])}">'
            f'<img src="{esc(cover)}" alt="{esc(project["cover_alt"])}" loading="lazy" decoding="async"></a>'
        )
        title_html = f'<a href="{esc(url)}">{esc(project["title"])}</a>'
        label = ("Читать кейс" if locale == "ru" else "Read case study") if detail else ui["explore"]
        action_html = f'<a class="project-link" href="{esc(url)}">{label} <span aria-hidden="true">→</span></a>'
        if detail and repo_url:
            action_html += f'<a class="project-repo-link" href="{esc(repo_url)}">GitHub ↗</a>'
    else:
        cover_html = f'<div class="project-cover static-cover"><img src="{esc(cover)}" alt="{esc(project["cover_alt"])}" loading="lazy" decoding="async"></div>'
        title_html = esc(project["title"])
        action_html = ""
    return (
        f'<article class="{" ".join(classes)}">{cover_html}<div class="project-card-body">'
        f'<div class="project-meta"><span>{esc(project["category"])}</span><span class="featured">{ui["badge"]}</span></div>'
        f'<h3>{title_html}</h3><p>{esc(project["summary"])}</p>{render_proof(project, locale)}<div class="tags">{render_tags(project["tags"])}</div>'
        f'{action_html}</div></article>'
    )


def render_catalog(project: dict, locale: str, details: dict | None = None) -> str:
    repo_url = project.get("url")
    detail = (details or {}).get(project["order"])
    url = case_relative_path(detail) if detail else repo_url
    title_html = f'<a href="{esc(url)}">{esc(project["title"])}</a>' if url else esc(project["title"])
    if detail:
        label = "Читать кейс" if locale == "ru" else "Read case study"
        action_html = f'<div class="catalog-actions"><a class="catalog-link" href="{esc(url)}">{label} →</a>'
        if repo_url:
            action_html += f'<a class="catalog-link project-repo-link" href="{esc(repo_url)}">GitHub ↗</a>'
        action_html += '</div>'
    elif repo_url:
        action_html = f'<a class="catalog-link" href="{esc(repo_url)}">GitHub ↗</a>'
    else:
        action_html = f'<span class="catalog-link catalog-demo">{esc(PROOF_ACCESS[locale][project["proof"]["access"]])}</span>'
    return (
        f'<article class="catalog-item" id="case-{project["order"]}"><div><h3>{title_html}</h3></div>'
        f'<div class="catalog-summary"><p>{esc(project["summary"])}</p>{render_proof(project, locale)}</div>{action_html}</article>'
    )


def build_profile_schema(data: dict, locale: str) -> dict:
    profile = localized_profile(data, locale)
    other = localized_profile(data, "en" if locale == "ru" else "ru")
    page_url = SITE_URL if locale == "ru" else SITE_URL + "en/"
    return {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "@id": page_url + "#profile",
        "url": page_url,
        "inLanguage": locale,
        "name": profile["seo_title"],
        "description": profile["seo_description"],
        "mainEntity": {
            "@type": "Person",
            "@id": PERSON_ID,
            "name": profile["name"],
            "alternateName": other["name"],
            "url": SITE_URL,
            "jobTitle": profile["job_title"],
            "description": profile["summary"],
            "image": profile["avatar"],
            "sameAs": [profile[key] for key in ("github", "linkedin", "setka")],
            "knowsAbout": list(dict.fromkeys(profile["career_skills"] + (data["core_ru"] if locale == "ru" else data["core"]))),
        },
    }


def render_career(profile: dict, locale: str) -> str:
    areas = "Направления работы" if locale == "ru" else "Architecture roles"
    skills = "Компетенции" if locale == "ru" else "Skills"
    evidence = "".join(f"<li>{esc(item)}</li>" for item in profile["career_evidence"])
    return (
        f'<section class="approach-section" id="experience"><div class="section-heading">'
        f'<h2>{esc(profile["career_heading"])}</h2><p class="section-lead">{esc(profile["career_intro"])}</p>'
        f'</div><div class="approach-grid"><div><ul class="career-evidence">{evidence}</ul></div>'
        f'<div><h3>{areas}</h3><p>{esc(profile["role_focus"])}</p>'
        f'<p>{esc(profile["work_format"])}</p><h3>{skills}</h3><div class="tags">{render_tags(profile["career_skills"])}</div></div></div></section>'
    )


def build_profile_markdown(data: dict, locale: str) -> str:
    profile = localized_profile(data, locale)
    page_url = SITE_URL if locale == "ru" else SITE_URL + "en/"
    lines = [
        f'# {profile["name"]} — {profile["headline"]}', "",
        f'[{profile["seo_title"]}]({page_url})', "",
        profile["summary"], "", profile["location"], "",
        f'## {profile["career_heading"]}', "", profile["career_intro"], "", profile["role_focus"], "", profile["work_format"], "",
        *[f"- {item}" for item in profile["career_evidence"]], "",
        ", ".join(profile["career_skills"]), "",
        "## Архитектурные кейсы" if locale == "ru" else "## Architecture cases", "",
    ]
    details = load_case_details(data)
    for item in sorted(data["projects"], key=lambda p: p["order"]):
        project = localized_project(item, locale)
        detail = details.get(project["order"])
        target = case_url(detail, locale) if detail else f'{page_url}#case-{project["order"]}'
        lines.extend([
            f'### [{project["title"]}]({target})', "",
            project["summary"], "",
            f'{PROOF_ACCESS[locale][project["proof"]["access"]]} · {PROOF_ORIGIN[locale][project["proof"]["origin"]]}',
            ", ".join(project["tags"]), "",
        ])
        if project.get("url"):
            lines.extend([f'[GitHub]({project["url"]})', ""])
    lines.extend(["## Архитектурные исследования" if locale == "ru" else "## Architecture research", "", f'[{("Каталог исследований" if locale == "ru" else "Research archive")}]({research_site.pairs()[locale]})', ""])
    lines.extend(["## Контакты" if locale == "ru" else "## Contact", "",
                  *[f'- [{key}]({profile[key]})' for key in ("github", "linkedin", "setka")],
                  f'- {profile["email"]}', ""])
    return "\n".join(lines)


def build_llms(data: dict) -> str:
    en = localized_profile(data, "en")
    ru = localized_profile(data, "ru")
    details = load_case_details(data)
    cases = []
    for order in sorted(details):
        detail = details[order]
        for locale in ("ru", "en"):
            cases.append(f'- [{detail[locale]["title"]}]({case_url(detail, locale)}): {detail[locale]["description"]}')
    return "\n".join([
        f'# {en["name"]} / {ru["name"]}', "",
        f'> {en["headline"]}. {en["career_intro"]}', "",
        "Official bilingual professional portfolio. The HTML pages are the canonical sources; the Markdown profiles are generated from the same public content.", "",
        "## Professional profile / Профессиональный профиль", "",
        f'- [Русский сайт]({SITE_URL}): {ru["seo_description"]}',
        f'- [English website]({SITE_URL}en/): {en["seo_description"]}',
        f'- [Профиль и кейсы в Markdown]({SITE_URL}profile.ru.md)',
        f'- [Profile and cases in Markdown]({SITE_URL}profile.en.md)',
        f'- [Public GitHub profile]({en["github"]})',
        "",
        "## Architecture case studies / Архитектурные кейсы",
        "",
        *cases, "",
        *research_site.llms_lines(),
    ])


def build_sitemap(data: dict) -> str:
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    xhtml = "http://www.w3.org/1999/xhtml"
    ET.register_namespace("", ns)
    ET.register_namespace("xhtml", xhtml)
    pairs = [{"ru": SITE_URL, "en": SITE_URL + "en/", "x-default": SITE_URL}]
    details = load_case_details(data)
    pairs.extend(case_alternates(details[order]) for order in sorted(details))
    pairs.extend(research_site.page_pairs())
    root = ET.Element(f"{{{ns}}}urlset")
    for urls in pairs:
        for locale in ("ru", "en"):
            url = ET.SubElement(root, f"{{{ns}}}url")
            ET.SubElement(url, f"{{{ns}}}loc").text = urls[locale]
            for lang, href in urls.items():
                ET.SubElement(url, f"{{{xhtml}}}link", {"rel": "alternate", "hreflang": lang, "href": href})
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def case_artifact_url(project: dict, detail: dict, path: str, raw: bool = False) -> str:
    repo = project["url"].rstrip("/")
    ref = quote(detail["source_ref"], safe="")
    file_path = quote(path, safe="/")
    if raw:
        return f'https://raw.githubusercontent.com/{repo.removeprefix("https://github.com/")}/{ref}/{file_path}'
    return f'{repo}/blob/{ref}/{file_path}'


def render_case_diagram(diagram: dict, locale: str) -> str:
    """Semantic, localized architecture overview; not an invented source diagram."""
    lanes = "".join(
        f'<div class="case-diagram-lane"><h4>{esc(lane["label"])}</h4>'
        f'<ul>{"".join(f"<li>{esc(node)}</li>" for node in lane["nodes"])}</ul></div>'
        for lane in diagram["lanes"]
    )
    return (f'<figure class="case-diagram"><h3>{esc(diagram["title"])}</h3>{lanes}'
            f'<figcaption>{esc(diagram["caption"])}</figcaption></figure>')


def render_case_figures(project: dict, detail: dict, locale: str) -> str:
    label = "Архитектурные материалы из репозитория" if locale == "ru" else "Architecture artifacts from the repository"
    original = "Открыть оригинал" if locale == "ru" else "Open original"
    figures = []
    for item in detail["figures"]:
        uri = case_artifact_url(project, detail, item["path"], raw=True)
        source = case_artifact_url(project, detail, item["path"])
        caption = esc(item[locale])
        figures.append(
            f'<figure class="case-source-figure"><a href="{esc(uri)}" aria-label="{caption}">'
            f'<img src="{esc(uri)}" alt="{caption}" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>'
            f'<figcaption>{caption} <a href="{esc(source)}">{original} ↗</a></figcaption></figure>'
        )
    if not figures:
        return ""
    return f'<div class="case-source-materials"><h3>{label}</h3><div class="case-figure-grid">{"".join(figures)}</div></div>'


def render_case_sources(project: dict, detail: dict, locale: str) -> str:
    if not detail["sources"]:
        return ""
    label = "Источники и документация" if locale == "ru" else "Sources and documentation"
    links = "".join(
        f'<li><a href="{esc(case_artifact_url(project, detail, item["path"]))}">{esc(item[locale])}</a></li>'
        for item in detail["sources"]
    )
    return f'<h3>{label}</h3><ul class="case-source-links">{links}</ul>'


def build_case_html(data: dict, project: dict, detail: dict, locale: str, details: dict) -> str:
    ui = UI[locale]
    profile = localized_profile(data, locale)
    project = localized_project(project, locale)
    copy = detail[locale]
    ru = locale == "ru"
    urls = case_alternates(detail)
    page_url = urls[locale]
    alt_locale = "en" if ru else "ru"
    alt_url = urls[alt_locale]
    title = copy["title"]
    description = copy["description"]
    home = "../../"
    asset_prefix = "../../" if ru else "../../../"
    style_version = asset_version(STYLE_FILE)
    evidence_style_version = asset_version(EVIDENCE_STYLE_FILE)
    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "@id": page_url + "#case",
        "url": page_url,
        "mainEntityOfPage": page_url,
        "inLanguage": locale,
        "headline": title,
        "description": description,
        "author": {"@type": "Person", "@id": PERSON_ID, "name": profile["name"], "url": SITE_URL},
        "articleSection": [section["title"] for section in copy["sections"]],
        "keywords": project["tags"],
        "isPartOf": {"@type": "WebSite", "url": SITE_URL, "name": profile["name"]},
    }
    cover = project.get("cover")
    if cover:
        schema["image"] = SITE_URL + cover.removeprefix("./")
    if project.get("url"):
        schema["citation"] = project["url"]
    alternates = "".join(f'<link rel="alternate" hreflang="{lang}" href="{url}">' for lang, url in urls.items())
    approach = "".join(f"<li>{esc(item)}</li>" for item in copy["approach"])
    sections = []
    for section in copy["sections"]:
        body = "".join(f"<p>{esc(paragraph)}</p>" for paragraph in section["paragraphs"])
        if section["id"] == "context":
            body = f'<p>{esc(copy["problem"])}</p>' + body
        if section["id"] == "architecture":
            body += render_case_diagram(copy["diagram"], locale)
            body += render_case_figures(project, detail, locale)
        if section["id"] == "tradeoffs":
            label = "Ключевые решения" if ru else "Key decisions"
            body += f'<h3>{label}</h3><ul class="case-decisions">{approach}</ul>'
        sections.append(f'<section id="{section["id"]}"><h2>{esc(section["title"])}</h2>{body}</section>')
    source_links = render_case_sources(project, detail, locale)
    evidence_links = "".join(
        f'<li><a href="{esc(item["url"])}">{esc(item["alt"])}</a></li>'
        for item in project.get("evidence", [])
    )
    if evidence_links:
        evidence_links = f'<ul class="case-evidence-links">{evidence_links}</ul>'
    repo = (f'<a class="button primary" href="{esc(project["url"])}">{"Публичный репозиторий" if ru else "Public repository"} ↗</a>'
            if project.get("url") else f'<a class="button primary" href="{home}#contact">{"Запросить демонстрацию" if ru else "Request a demonstration"}</a>')
    related = "".join(
        f'<li><a href="../{details[order]["slug"]}/">{esc(details[order][locale]["title"])}</a></li>'
        for order in detail.get("related", [])
    )
    if project.get("url") == "https://github.com/NesmachnyDN/obsidian-knowledge-platform":
        study_links = [e for e in research_site.sorted_studies(research_site.load_catalog()) if e["project"] == "OKP"][:3]
        if study_links:
            label = "Исследования проекта" if ru else "Project research"
            repo += f'<a class="button" href="{research_site.base(locale)}">{label} →</a>'
            related += "".join(f'<li><a href="{research_site.path(locale, e["slug"]+"/")}">{esc(e[locale]["title"])}</a></li>' for e in study_links)
    author_label = "Об авторе" if ru else "About the architect"
    home_label = "Портфолио" if ru else "Portfolio"
    related_label = "Связанные архитектурные кейсы" if ru else "Related architecture cases"
    evidence_label = "Результат и доказательства" if ru else "Evidence and scope"
    contents_label = "Содержание кейса" if ru else "Case contents"
    toc = "".join(f'<li><a href="#{section["id"]}">{esc(section["title"])}</a></li>' for section in copy["sections"])
    cover_html = (f'<img class="case-cover" src="{asset_prefix}{esc(cover.removeprefix("./"))}" alt="{esc(project["cover_alt"])}" decoding="async">'
                  if cover else "")
    image = schema.get("image", profile["avatar"])
    schema_json = json.dumps(schema, ensure_ascii=False).replace("</", "<\\/")
    return f'''<!doctype html>
<html lang="{locale}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0b1020"><title>{esc(title)}</title>
<meta name="description" content="{esc(description)}"><meta name="robots" content="index,follow,max-snippet:-1">
<meta property="og:type" content="article"><meta property="og:locale" content="{ui["locale"]}">
<meta property="og:locale:alternate" content="{UI[alt_locale]["locale"]}"><meta property="og:url" content="{page_url}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{esc(image)}"><meta name="twitter:card" content="summary">
<link rel="canonical" href="{page_url}">{alternates}
<link rel="icon" type="image/svg+xml" href="{asset_prefix}assets/favicon.svg">
<link rel="stylesheet" href="{asset_prefix}style.css?v={style_version}"><link rel="stylesheet" href="{asset_prefix}evidence.css?v={evidence_style_version}">
<script type="application/ld+json">{schema_json}</script></head>
<body><a class="skip-link" href="#content">{ui["skip"]}</a>
<header class="site-header"><a class="brand" href="{home}" aria-label="{home_label}">DN</a>
<div class="header-actions"><nav aria-label="{ui["aria_nav"]}"><a href="{home}#work">{home_label}</a><a href="{home}#experience">{author_label}</a><a href="{research_site.base(locale)}">{ "Исследования" if locale == "ru" else "Research" }</a><a href="{home}#contact">{ui["nav_contact"]}</a></nav>
<a class="language-switch" href="{alt_url}" hreflang="{alt_locale}">{alt_locale.upper()}</a></div></header>
<main id="content" class="case-page">
<nav class="case-breadcrumb" aria-label="{home_label}"><a href="{home}">{home_label}</a><span aria-hidden="true">/</span><a href="{home}#work">{ui["nav_all"]}</a></nav>
<article class="case-article"><header class="case-intro">
<p class="eyebrow">{esc(project["category"])}</p><h1>{esc(title)}</h1>
<p class="section-lead">{esc(description)}</p>
<p class="case-byline"><a href="{home}#experience">{esc(profile["name"])}</a></p>
{render_proof(project, locale)}<div class="tags">{render_tags(project["tags"])}</div>
{cover_html}
</header><nav class="case-toc" aria-label="{contents_label}"><h2>{contents_label}</h2><ul>{toc}<li><a href="#evidence">{evidence_label}</a></li></ul></nav>
{"".join(sections)}
<section id="evidence"><h2>{evidence_label}</h2><p>{esc(copy["evidence"])}</p>{source_links}{evidence_links}<div class="actions">{repo}</div></section>
</article><aside class="case-related"><h2>{related_label}</h2><ul>{related}</ul><a href="{home}#work">{ui["nav_all"]} →</a></aside>
</main><footer><span>© {esc(profile["name"])}</span><a href="{home}">{home_label}</a></footer>
</body></html>'''


def build_html(data: dict, locale: str = "ru") -> str:
    ui = UI[locale]
    profile = localized_profile(data, locale)
    projects = [localized_project(p, locale) for p in sorted(data["projects"], key=lambda p: p["order"])]
    featured = [p for p in projects if p["featured"]]
    asset_prefix = "./" if locale == "ru" else "../"
    page_url = SITE_URL if locale == "ru" else SITE_URL + "en/"
    alt_url = SITE_URL + "en/" if locale == "ru" else SITE_URL
    alt_label = "EN" if locale == "ru" else "RU"
    style_version = asset_version(STYLE_FILE)
    evidence_style_version = asset_version(EVIDENCE_STYLE_FILE)
    categories = list(dict.fromkeys(p["category"] for p in projects))
    cat_nav = "".join(f'<a href="#category-{i}">{esc(c)}</a>' for i, c in enumerate(categories, 1))
    details = load_case_details(data)
    cards = "\n".join(render_card(p, ui, asset_prefix, locale, details) for p in featured)
    sections = []
    for i, category in enumerate(categories, 1):
        items = "\n".join(render_catalog(p, locale, details) for p in projects if p["category"] == category)
        sections.append(f'<section class="portfolio-section" id="category-{i}"><div class="catalog-heading"><h2>{esc(category)}</h2></div><div class="catalog-list">{items}</div></section>')
    if locale == "ru":
        focus_items = "".join(f'<li><span class="focus-index">0{i}</span><strong class="focus-title">{esc(data["focus_ru"][key]["title"])}</strong><p class="focus-detail">{esc(data["focus_ru"][key]["detail"])}</p></li>' for i, key in enumerate(data["focus"], 1))
        core = data["core_ru"]
    else:
        focus_items = "".join(f'<li><span class="focus-index">0{i}</span><strong class="focus-title">{esc(key)}</strong><p class="focus-detail">{esc(data["focus_details"][key])}</p></li>' for i, key in enumerate(data["focus"], 1))
        core = data["core"]
    structured = build_profile_schema(data, locale)
    career = render_career(profile, locale)
    return f'''<!doctype html><html lang="{ui['lang']}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b1020"><title>{esc(profile['seo_title'])}</title><meta name="description" content="{esc(profile['seo_description'])}"><meta name="robots" content="index,follow,max-snippet:-1"><meta property="og:type" content="profile"><meta property="og:locale" content="{ui['locale']}"><meta property="og:url" content="{page_url}"><meta property="og:title" content="{esc(profile['seo_title'])}"><meta property="og:description" content="{esc(profile['seo_description'])}"><meta property="og:locale:alternate" content="{UI['en' if locale == 'ru' else 'ru']['locale']}"><meta name="twitter:card" content="summary"><meta property="og:image" content="{esc(data['profile']['avatar'])}"><link rel="canonical" href="{page_url}"><link rel="alternate" hreflang="ru" href="{SITE_URL}"><link rel="alternate" hreflang="en" href="{SITE_URL}en/"><link rel="alternate" hreflang="x-default" href="{SITE_URL}"><link rel="stylesheet" href="{asset_prefix}style.css?v={style_version}"><link rel="stylesheet" href="{asset_prefix}evidence.css?v={evidence_style_version}"><link rel="stylesheet" href="{asset_prefix}research.css?v={asset_version(ROOT / "site" / "research.css")}"><script type="application/ld+json">{json.dumps(structured,ensure_ascii=False).replace('</','<\\/')}</script></head><body><a class="skip-link" href="#content">{ui['skip']}</a><header class="site-header"><a class="brand" href="#top" aria-label="{ui['aria_top']}">DN</a><div class="header-actions"><nav aria-label="{ui['aria_nav']}"><a href="#experience">{esc(profile['career_heading'])}</a><a href="#selected">{ui['nav_selected']}</a><a href="#work">{ui['nav_all']}</a><a href="{research_site.base(locale)}">{"Исследования" if locale == "ru" else "Research"}</a><a href="#focus">{ui['nav_focus']}</a><a href="#contact">{ui['nav_contact']}</a></nav><a class="language-switch" href="{alt_url}" hreflang="{'en' if locale=='ru' else 'ru'}">{alt_label}</a></div></header><main id="content"><section class="hero" id="top"><div class="hero-copy"><p class="eyebrow">{ui['portfolio']}</p><h1>{esc(profile['name'])}</h1><p class="headline">{esc(profile['headline'])}</p><p class="hero-summary">{esc(profile['summary'])}</p><p class="muted">{esc(profile['location'])}</p><div class="actions"><a class="button primary" href="#selected">{ui['view']}</a><a class="button" href="{esc(data['profile']['linkedin'])}">LinkedIn ↗</a><a class="button" href="{esc(data['profile']['github'])}">GitHub ↗</a><a class="button" href="{esc(data['profile']['setka'])}">{ui['setka']} ↗</a></div></div><aside class="hero-panel" aria-label="{ui['aria_overview']}"><div class="portrait-row"><img class="portrait" src="{esc(data['profile']['avatar'])}" alt="{esc(profile['name'])}" width="96" height="96"><div><p class="eyebrow">{ui['overview']}</p><strong class="portrait-name">{esc(profile['name'])}</strong><span class="portrait-role">{esc(profile['headline'])}</span></div></div><div class="metrics"><div><strong>{len(projects)}</strong><span>{ui['cases']}</span></div><div><strong>{len(featured)}</strong><span>{ui['selected_works']}</span></div><div><strong>{len(data['focus'])}</strong><span>{ui['tracks']}</span></div></div><div class="hero-rule"></div><p class="panel-label">{ui['core']}</p><div class="tags large">{render_tags(core)}</div></aside></section>{career}<section class="selected-section" id="selected"><div class="section-heading content-heading"><p class="eyebrow">{ui['selected']}</p><h2>{ui['selected_title']}</h2><p class="section-lead">{ui['selected_lead']}</p></div><div class="featured-grid">{cards}</div></section>{research_site.home_cta(locale, research_site.load_catalog())}<section class="work-index" id="work"><div><p class="eyebrow">{ui['all']}</p><h2>{ui['all_title']}</h2></div><div class="track-links">{cat_nav}</div></section>{''.join(sections)}<section class="focus-section" id="focus"><div class="section-heading"><p class="eyebrow">{ui['discipline']}</p><h2>{ui['focus_title']}</h2></div><ul class="focus-grid">{focus_items}</ul></section><section class="contact-section" id="contact"><div><p class="eyebrow">{ui['contact']}</p><h2>{ui['links']}</h2></div><div class="contact-links"><a href="mailto:{esc(data['profile']['email'])}">{esc(data['profile']['email'])}</a><a rel="me" href="{esc(data['profile']['linkedin'])}">LinkedIn ↗</a><a rel="me" href="{esc(data['profile']['github'])}">GitHub ↗</a><a rel="me" href="{esc(data['profile']['setka'])}">{ui['setka']} ↗</a><a href="{asset_prefix}profile.{locale}.md">{'Профиль в Markdown' if locale == 'ru' else 'Profile in Markdown'}</a></div></section></main><footer><span>© {esc(profile['name'])}</span><span>{ui['footer']}</span></footer></body></html>'''


def main() -> None:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    validate(data)
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    (OUTPUT_DIR / "en").mkdir(parents=True)
    callback_dir = OUTPUT_DIR / "oauth" / "avito" / "callback"
    callback_dir.mkdir(parents=True)
    (callback_dir / "index.html").write_text(
        """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="robots" content="noindex,nofollow">
  <title>Avito API — OAuth callback</title>
</head>
<body>
  <main>
    <h1>Avito API</h1>
    <p>Техническая callback-страница персональной интеграции с Avito API.</p>
    <p>Если вы были перенаправлены сюда после авторизации, это окно можно закрыть.</p>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "index.html").write_text(build_html(data, "ru"), encoding="utf-8")
    (OUTPUT_DIR / "en" / "index.html").write_text(build_html(data, "en"), encoding="utf-8")
    details = load_case_details(data)
    for project in data["projects"]:
        detail = details.get(project["order"])
        if detail is None:
            continue
        for locale in ("ru", "en"):
            base = OUTPUT_DIR if locale == "ru" else OUTPUT_DIR / "en"
            directory = base / case_relative_path(detail)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "index.html").write_text(build_case_html(data, project, detail, locale, details), encoding="utf-8")
    research = research_site.load_catalog()
    research_site.write_pages(OUTPUT_DIR, research, {lang: localized_profile(data, lang) for lang in ("ru", "en")})
    shutil.copy2(ROOT / "site" / "research.css", OUTPUT_DIR / "research.css")
    shutil.copy2(STYLE_FILE, OUTPUT_DIR / "style.css")
    shutil.copy2(EVIDENCE_STYLE_FILE, OUTPUT_DIR / "evidence.css")
    shutil.copytree(ASSET_DIR, OUTPUT_DIR / "assets")
    (OUTPUT_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (OUTPUT_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n", encoding="utf-8")
    (OUTPUT_DIR / "sitemap.xml").write_text(build_sitemap(data), encoding="utf-8")
    (OUTPUT_DIR / "llms.txt").write_text(build_llms(data), encoding="utf-8")
    shutil.copy2(ROOT / "site" / "indexnow-key.txt", OUTPUT_DIR / "indexnow-key.txt")
    for locale in ("ru", "en"):
        (OUTPUT_DIR / f"profile.{locale}.md").write_text(build_profile_markdown(data, locale), encoding="utf-8")
    print(f"Built 2 portfolio pages and {2 * len(details)} localized case pages and {2 * sum(1 for _ in research_site.page_specs(research))} research pages")


if __name__ == "__main__":
    main()
