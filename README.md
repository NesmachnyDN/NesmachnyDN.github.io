# Dmitry Nesmachny — Architecture Portfolio

Source repository for the personal architecture portfolio published at https://nesmachniy.ru/.

The root page is Russian by default and is intended as the primary permanent-employment portfolio. The English version is published at https://nesmachniy.ru/en/ and both versions provide an RU/EN switcher.

The site is generated from `portfolio.json` by `scripts/build_site.py` and deployed through GitHub Actions. The Pages workflow validates pull requests and builds the site; only `main` (or explicit manual dispatch on `main`) uploads and deploys the `_site` artifact.

## Local validation

```bash
python -m unittest discover -s tests -p 'test_*.py'
python scripts/build_site.py
python scripts/validate_site.py
```

Generated `_site/` content is intentionally not committed.

## Search and AI discovery

Each curated case has a standalone thematic landing page at `/cases/<slug>/`
and `/en/cases/<slug>/` with its own title, description, self-canonical URL,
reciprocal language links, Article markup, related-case navigation and evidence
links. The existing homepage catalog anchors are retained. The XML sitemap,
Markdown profiles and llms.txt include canonical case URLs.

The case narratives are kept in `case-details.json`, keyed by the stable project
order in `portfolio.json`. This intentionally keeps editorial public case content
separate from synchronized portfolio facts. Add a unique slug and both localized
narratives (context, architecture, trade-offs, validation), a localized logical
overview, and the public repository-relative supporting sources, preserving
source and provenance limits, for each new case; a case
without curated details may still appear on the homepage. Slugs should remain
stable after publication. The detail pages reference public repositories where
available and explicitly mark the personal live-demo case as non-public.
Source figures are rendered responsively from the referenced project's public
image artifacts with localized captions and a link to the original. Every
case also has a semantic HTML architecture overview, readable without
JavaScript or image recognition. The llms.txt entries contain thematic
descriptions. Do not copy private documents or invent project results.


Canonical site: https://nesmachniy.ru/ (RU) and https://nesmachniy.ru/en/ (EN).
The static build emits reciprocal hreflang, a localized ProfilePage/Person JSON-LD
with one stable person identity, an XML sitemap, robots.txt, llms.txt and bilingual
Markdown profiles with links to the original portfolio cases. The public HTML and
Markdown use the same portfolio.json data; update source facts there, not the
generated files. Keep career claims aligned with the verified professional profile.
The Markdown endpoints are optional convenience for agents, not an indexing or
ranking guarantee. The OAuth callback remains outside the sitemap and noindex.

After deployment, monitor indexing in Google Search Console, Bing Webmaster Tools
and Yandex Webmaster; submit the canonical sitemap where property access exists.

After successful production deployment the workflow runs
`python scripts/notify_indexnow.py`, comparing the live sitemap with the deployed
source before notifying IndexNow participants. The notification check is non-blocking
for site availability and can be re-run manually after deployment. The key
file is a public domain-verification token, not an account credential.
An accepted notification requests re-crawling, but is not proof of indexing.

### Architecture research archive

The independent bilingual archive lives at `/research/` and `/en/research/`.
`research-catalog.json` is the editorial publication layer, separate from the
portfolio case dataset. Static topic pages and eight-entry pagination are
generated with stable detail URLs and reciprocal language links. Each study has
a status (executed experiment, tested prototype, or research analysis), standalone
problem/question/method/findings/application/limitations, a localized semantic diagram, and commit-pinned
public sources. The site build includes every archive page in the sitemap and
research entries in llms.txt; the normal Pages validation and IndexNow job apply.

For a new public research publication, produce a reviewed JSON export with
schema_version 2 and one or more complete standalone studies in the same format as
`research-catalog.json`. Use a permanent slug, an original catalog publication
date, a topic and evidence status, both languages, and exact public artifact
links. Include a stable ARL ID and at least 300 words of substantive content in each language, explain metrics and results, distinguish observations from expectations, include actionable recommendations and keep source-project terminology in the evidence appendix. The v2 import rejects older abbreviated exports. Do not mix private vault material or confidential project evidence into
the export. Research analyses must not be labeled executed experiments.
The intended producer is the separate architecture-research-lab publication
workflow; it may submit an ordinary portfolio PR using:

```sh
python scripts/import_research.py --input /path/to/reviewed-export.json --check
python scripts/import_research.py --input /path/to/reviewed-export.json
python -m unittest discover -s tests -p 'test_*.py'
python scripts/build_site.py
python scripts/add_favicon.py
python scripts/validate_site.py
```

The importer is idempotent by slug, preserves the original publication date, and
never deletes existing studies. It validates contract shape and pinned URLs, not
the truth or publication rights of a study; review in the producer and portfolio
PR is required. No cross-repository credential, external fetch or automatic
publication from unreviewed content is introduced.

