import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import research_site as site
from import_research import merged

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.catalog=site.load_catalog()
    def test_paginated_archive_covers_all_studies(self):
        specs=list(site.list_pages(self.catalog))
        general=[spec for spec in specs if spec[1] is None]
        n=len(self.catalog["studies"])
        self.assertEqual(len(general),(n+site.PAGE_SIZE-1)//site.PAGE_SIZE)
        self.assertEqual([len(s[4]) for s in general], [min(site.PAGE_SIZE,n-i) for i in range(0,n,site.PAGE_SIZE)])
        self.assertEqual({e["slug"] for spec in general for e in spec[4]}, {e["slug"] for e in self.catalog["studies"]})
        urls=site.page_pairs(self.catalog)
        self.assertEqual(len(urls),len({u["ru"] for u in urls}))
        for t in site.TOPICS:
            self.assertEqual({e["slug"] for spec in specs if spec[1]==t for e in spec[4]},{e["slug"] for e in self.catalog["studies"] if e["topic"]==t})
    def test_more_studies_scale_without_changing_detail_urls(self):
        bigger=copy.deepcopy(self.catalog)
        for i in range(24):
            e=copy.deepcopy(next(e for e in bigger["studies"] if e["topic"]=="search")); e["slug"]=f"test-study-{i}"
            for lang in site.LOCALES:
                e[lang]["title"]+=f" {i}"; e[lang]["description"]+=f" {i}"
            bigger["studies"].append(e)
        site.validate_catalog(bigger)
        self.assertEqual(len([s for s in site.list_pages(bigger) if s[1] is None]),(len(bigger["studies"])+site.PAGE_SIZE-1)//site.PAGE_SIZE)
        self.assertIn(site.pairs("topic/search/page/2/"),site.page_pairs(bigger))
        self.assertTrue(set(s[0] for s in site.page_specs(self.catalog) if s[1]) <= set(s[0] for s in site.page_specs(bigger) if s[1]))
    def test_import_idempotent_and_no_delete(self):
        subset={"schema_version":2,"studies":[copy.deepcopy(self.catalog["studies"][0])]}
        self.assertEqual(merged(self.catalog,subset),self.catalog)
        subset["studies"][0]["published"]="2027-01-03"
        with self.assertRaises(ValueError): merged(self.catalog,subset)
    def test_reject_duplicate_and_unpinned_sources(self):
        doc=copy.deepcopy(self.catalog)
        doc["studies"].append(doc["studies"][0])
        with self.assertRaises(ValueError): site.validate_catalog(doc)
        doc=copy.deepcopy(self.catalog); doc["studies"][0]["sources"][0]["url"]="https://github.com/NesmachnyDN/knowledge-metamodel/blob/develop/docs/test.md"
        with self.assertRaises(ValueError): site.validate_catalog(doc)
    def test_reject_short_and_project_dependent_article(self):
        doc=copy.deepcopy(self.catalog)
        for key in site.SECTIONS: doc["studies"][0]["en"]["sections"][key]=["Brief."]
        doc["studies"][0]["en"]["tables"]={}
        with self.assertRaises(ValueError): site.validate_catalog(doc)
        doc=copy.deepcopy(self.catalog); doc["studies"][0]["ru"]["sections"]["problem"][0]+=" KMM"
        with self.assertRaises(ValueError): site.validate_catalog(doc)
    def test_home_cta_does_not_duplicate_archive(self):
        for lang in site.LOCALES:
            cta=site.home_cta(lang,self.catalog)
            self.assertIn(site.base(lang),cta)
            for e in self.catalog["studies"]: self.assertNotIn(e[lang]["title"],cta)

