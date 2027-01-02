#!/usr/bin/env python3
"""Merge an explicitly reviewed public research export into the portfolio catalog."""
import argparse
import json
from pathlib import Path
import tempfile
from research_site import CATALOG, load_catalog, validate_catalog

def merged(current, incoming):
    validate_catalog(current)
    validate_catalog(incoming)
    by_slug = {e["slug"]: e for e in current["studies"]}
    for e in incoming["studies"]:
        if e["slug"] in by_slug and e["published"] != by_slug[e["slug"]]["published"]:
            raise ValueError(f"{e['slug']}: publication date must be preserved")
        by_slug[e["slug"]] = e
    result = {"schema_version": 2, "studies": list(by_slug.values())}
    return validate_catalog(result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local reviewed bilingual export; never fetched automatically")
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--check", action="store_true", help="Validate proposed merge without writing")
    args = parser.parse_args()
    result = merged(load_catalog(args.catalog), load_catalog(args.input))
    if not args.check:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.catalog.parent, delete=False) as f:
            json.dump(result,f,ensure_ascii=False,indent=2); f.write("\n")
        Path(f.name).replace(args.catalog)
    print(f"Validated {len(result['studies'])} studies" + (" (no write)" if args.check else ""))

if __name__ == "__main__":
    main()

