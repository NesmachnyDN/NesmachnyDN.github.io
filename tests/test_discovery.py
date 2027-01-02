import importlib.util
from xml.etree import ElementTree as ET
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "portfolio.json").read_text(encoding="utf-8"))

    def test_profile_identity_and_evidence(self):
        for locale in ("ru", "en"):
            with self.subTest(locale=locale):
                profile = site.localized_profile(self.data, locale)
                page = site.build_html(self.data, locale)
                schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
                self.assertEqual(schema["@type"], "ProfilePage")
                self.assertEqual(schema["mainEntity"]["@id"], site.PERSON_ID)
                self.assertEqual(schema["mainEntity"]["jobTitle"], profile["job_title"])
                for fact in profile["career_evidence"]:
                    self.assertIn(site.esc(fact), page)
                self.assertIn('id="experience"', page)
                self.assertIn(f'profile.{locale}.md', page)
                for project in self.data["projects"]:
                    self.assertIn(f'id="case-{project["order"]}"', page)

    def test_markdown_is_complete_and_localized(self):
        llms = site.build_llms(self.data)
        for locale in ("ru", "en"):
            profile = site.localized_profile(self.data, locale)
            md = site.build_profile_markdown(self.data, locale)
            self.assertIn(profile["name"], md)
            self.assertIn(profile["career_intro"], md)
            self.assertIn(f'profile.{locale}.md', llms)
            for project in self.data["projects"]:
                localized = site.localized_project(project, locale)
                self.assertIn(localized["summary"], md)
                details = site.load_case_details(self.data)
                if project["order"] in details:
                    self.assertIn(site.case_url(details[project["order"]], locale), md)
                else:
                    self.assertIn(f'#case-{project["order"]}', md)
                self.assertIn(site.PROOF_ORIGIN[locale][project["proof"]["origin"]], md)
                if localized.get("url"):
                    self.assertIn(localized["url"], md)

    def test_curated_cases_have_unique_localized_landing_pages(self):
        details = site.load_case_details(self.data)
        self.assertTrue(details)
        self.assertTrue(set(details) <= {project["order"] for project in self.data["projects"]})
        urls, titles, descriptions = set(), set(), set()
        for project in self.data["projects"]:
            if project["order"] not in details:
                continue
            detail = details[project["order"]]
            for locale in ("ru", "en"):
                page = site.build_case_html(self.data, project, detail, locale, details)
                canonical = site.case_url(detail, locale)
                self.assertNotIn(canonical, urls)
                urls.add(canonical)
                fields = detail[locale]
                self.assertNotIn(fields["title"], titles)
                self.assertNotIn(fields["description"], descriptions)
                titles.add(fields["title"])
                descriptions.add(fields["description"])
                self.assertIn(f'<title>{site.esc(fields["title"])}</title>', page)
                self.assertIn(f'<link rel="canonical" href="{canonical}">', page)
                self.assertEqual(page.count("<h1>"), 1)
                for text in (fields["problem"], fields["evidence"], *fields["approach"]):
                    self.assertIn(site.esc(text), page)
                for lang, href in site.case_alternates(detail).items():
                    self.assertIn(f'hreflang="{lang}" href="{href}"', page)
                schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
                self.assertEqual(schema["@type"], "Article")
                self.assertEqual(schema["author"]["@id"], site.PERSON_ID)
                if project.get("url"):
                    self.assertIn(f'href="{project["url"]}"', page)
                    self.assertEqual(schema["citation"], project["url"])
                else:
                    self.assertNotIn("citation", schema)
                for other in detail["related"]:
                    self.assertIn(f'href="../{details[other]["slug"]}/"', page)
                self.assertIn(f'href="{site.case_relative_path(detail)}"', site.build_html(self.data, locale))

        root = ET.fromstring(site.build_sitemap(self.data))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        entries = [item.findtext("s:loc", namespaces=ns) for item in root.findall("s:url", ns)]
        self.assertEqual(len(entries), len(set(entries)))
        self.assertEqual(set(entries), urls | {site.SITE_URL, site.SITE_URL + "en/"} | {pair[lang] for pair in site.research_site.page_pairs() for lang in ("ru", "en")})

    def test_case_content_preserves_status_and_provenance(self):
        details = site.load_case_details(self.data)
        for locale in ("ru", "en"):
            okp = next(p for p in self.data["projects"] if p["order"] == 41)
            page = site.build_case_html(self.data, okp, details[41], locale, details)
            self.assertIn("pre-alpha", page)
            self.assertIn(site.PROOF_ORIGIN[locale][okp["proof"]["origin"]], page)
            personal = next(p for p in self.data["projects"] if p["order"] == 42)
            page = site.build_case_html(self.data, personal, details[42], locale, details)
            self.assertNotIn("github.com/NesmachnyDN/career-branding", page)

    def test_expanded_case_content_and_source_artifacts(self):
        details = site.load_case_details(self.data)
        self.assertEqual(set(details), {project["order"] for project in self.data["projects"]})
        public = 0
        image_count = 0
        for project in self.data["projects"]:
            detail = details[project["order"]]
            if project.get("url"):
                public += 1
                self.assertTrue(detail["sources"])
            else:
                self.assertEqual(detail["sources"], [])
                self.assertEqual(detail["figures"], [])
            image_count += len(detail["figures"])
            for lang in ("ru", "en"):
                copy = detail[lang]
                page = site.build_case_html(self.data, project, detail, lang, details)
                self.assertIn('class="case-toc"', page)
                self.assertEqual([s["id"] for s in copy["sections"]], list(site.CASE_SECTION_IDS))
                for section in copy["sections"]:
                    self.assertIn(f'id="{section["id"]}"', page)
                    for paragraph in section["paragraphs"]:
                        self.assertIn(site.esc(paragraph), page)
                self.assertIn('class="case-diagram"', page)
                self.assertIn(site.esc(copy["diagram"]["caption"]), page)
                for lane in copy["diagram"]["lanes"]:
                    self.assertIn(site.esc(lane["label"]), page)
                    for node in lane["nodes"]:
                        self.assertIn(site.esc(node), page)
                for source in detail["sources"]:
                    self.assertIn(site.case_artifact_url(project, detail, source["path"]), page)
                    self.assertIn(site.esc(source[lang]), page)
                for figure in detail["figures"]:
                    uri = site.case_artifact_url(project, detail, figure["path"], raw=True)
                    self.assertIn(f'src="{uri}" alt="{site.esc(figure[lang])}" loading="lazy"', page)
                self.assertIn(copy["description"], site.build_llms(self.data))
        self.assertEqual(public, 12)
        self.assertGreater(image_count, 0)

    def test_validation_requires_both_locales(self):
        self.data["profile"]["ru"].pop("career_evidence")
        with self.assertRaises(ValueError):
            site.validate(self.data)
