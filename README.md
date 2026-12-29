# Dmitry Nesmachny — Architecture Portfolio

Source repository for the personal architecture portfolio published at https://nesmachniy.ru/.

The root page is Russian by default and is intended as the primary permanent-employment portfolio. The English version is published at https://nesmachniy.ru/en/ and both versions provide an RU/EN switcher.

The site is generated from `portfolio.json` by `scripts/build_site.py` and deployed through GitHub Actions. The Pages workflow runs only for `main` (or explicit manual dispatch): it executes regression tests, builds both localized pages, validates the generated site and publishes the `_site` artifact.

## Local validation

```bash
python -m unittest discover -s tests -p 'test_*.py'
python scripts/build_site.py
python scripts/validate_site.py
```

Generated `_site/` content is intentionally not committed.

## Search and AI discovery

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

For changed canonical pages, after successful production deployment run
`python scripts/notify_indexnow.py` to notify IndexNow participants. The key
file is a public domain-verification token, not an account credential.
An accepted notification requests re-crawling, but is not proof of indexing.
