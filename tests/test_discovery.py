import importlib.util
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
                self.assertIn(f'#case-{project["order"]}', md)
                self.assertIn(site.PROOF_ORIGIN[locale][project["proof"]["origin"]], md)
                if localized.get("url"):
                    self.assertIn(localized["url"], md)

    def test_validation_requires_both_locales(self):
        self.data["profile"]["ru"].pop("career_evidence")
        with self.assertRaises(ValueError):
            site.validate(self.data)
