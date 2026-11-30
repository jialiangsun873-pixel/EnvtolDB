#!/usr/bin/env python3
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# Isolated builds use dist/; the deployed repository itself is the site root.
DIST = ROOT / "dist" if (ROOT / "dist" / "index.html").exists() else ROOT
CONTENT = ROOT / "content"


class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()
        self.duplicate_ids = set()
        self.text = []
        self.tables = []
        self.table_stack = []
        self.row = None
        self.has_css = False
        self.has_js = False
        self.has_main = False
        self.primary_nav_links = 0
        self.nav_depth = 0
        self.refreshes = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if "id" in attr:
            if attr["id"] in self.ids:
                self.duplicate_ids.add(attr["id"])
            self.ids.add(attr["id"])
        if tag == "main":
            self.has_main = True
        if tag == "link" and attr.get("rel") == "stylesheet" and attr.get("href", "").endswith("assets/site.css"):
            self.has_css = True
        if tag == "script" and attr.get("src", "").endswith("assets/site.js"):
            self.has_js = True
        if tag == "meta" and attr.get("http-equiv", "").lower() == "refresh":
            self.refreshes.append(attr.get("content", ""))
        if tag == "nav" and "primary-nav" in attr.get("class", "").split():
            self.nav_depth += 1
        if tag == "a" and self.nav_depth:
            self.primary_nav_links += 1
        for key in ("href", "src"):
            if key in attr:
                self.links.append((tag, key, attr[key]))
        if tag == "table":
            self.table_stack.append({"headers": 0, "rows": 0, "errors": []})
        elif tag == "tr" and self.table_stack:
            self.row = {"cells": 0, "headers": 0}
        elif tag in ("td", "th") and self.row is not None:
            self.row["cells"] += max(1, int(attr.get("colspan", "1")))
            if tag == "th":
                self.row["headers"] += 1

    def handle_endtag(self, tag):
        if tag == "nav" and self.nav_depth:
            self.nav_depth -= 1
        if tag == "tr" and self.table_stack and self.row is not None:
            table = self.table_stack[-1]
            if self.row["headers"]:
                if table["headers"] and table["headers"] != self.row["cells"]:
                    table["errors"].append(f"header has {self.row['cells']} cells; expected {table['headers']}")
                table["headers"] = self.row["cells"]
            elif table["headers"] and self.row["cells"] != table["headers"]:
                table["errors"].append(f"row has {self.row['cells']} cells; expected {table['headers']}")
            table["rows"] += 1
            self.row = None
        elif tag == "table" and self.table_stack:
            self.tables.append(self.table_stack.pop())

    def handle_data(self, data):
        self.text.append(data)


def resolve_local(page, href, out):
    parts = urlsplit(href)
    if parts.scheme or parts.netloc or href.startswith(("javascript:", "mailto:", "tel:", "data:")):
        return None, None
    if not parts.path:
        return page, parts.fragment
    path = unquote(parts.path)
    candidate = out / path.lstrip("/") if path.startswith("/") else page.parent / path
    if candidate.is_dir():
        candidate = candidate / "index.html"
    elif not candidate.suffix:
        for option in (candidate.with_suffix(".html"), candidate / "index.html"):
            if option.exists():
                candidate = option
                break
    return candidate.resolve(), parts.fragment


def main():
    errors = []
    warnings = []
    stats = json.loads((CONTENT / "release_stats.json").read_text(encoding="utf-8"))
    pages = json.loads((CONTENT / "pages.json").read_text(encoding="utf-8"))["pages"]

    if sum(item["records"] for item in stats["experiment_sources"]) != stats["metrics"]["experiments"]:
        errors.append("experimental source counts do not sum to the release total")
    if sum(item["species"] for item in stats["pools"]) != stats["metrics"]["species"]:
        errors.append("pool species counts do not sum to the release total")
    if sum(item["proteins"] for item in stats["pools"]) != stats["metrics"]["proteins"]:
        errors.append("pool protein counts do not sum to the release total")

    html_files = sorted(DIST.rglob("*.html"))
    parsed = {}
    for path in html_files:
        parser = SiteParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parsed[path] = parser
        rel = path.relative_to(DIST).as_posix()
        if not parser.has_css:
            errors.append(f"{rel}: missing shared stylesheet")
        if not parser.has_js:
            errors.append(f"{rel}: missing shared script")
        if not parser.has_main:
            errors.append(f"{rel}: missing main landmark")
        immersive_viewer = rel == "protein/viewer3d.html" and "viewer" in parser.ids
        if parser.primary_nav_links != 5 and not immersive_viewer:
            errors.append(f"{rel}: primary navigation has {parser.primary_nav_links} links; expected 5")
        if parser.duplicate_ids:
            errors.append(f"{rel}: duplicate ids {sorted(parser.duplicate_ids)}")
        for index, table in enumerate(parser.tables, 1):
            for message in table["errors"]:
                errors.append(f"{rel}: table {index}: {message}")
        text = " ".join(parser.text)
        stale_patterns = [
            r"All curated species \(\d+\)",
            r"973,?185 experimental",
            r"539,70[89] experimental",
            r"539,714 条实验",
            r"921,?600 UniProt",
            r"921,?600-protein",
            r"55\.4% of the 921,?600",
        ]
        for pattern in stale_patterns:
            if re.search(pattern, text, flags=re.I):
                errors.append(f"{rel}: stale release copy matching {pattern}")

    for page in pages:
        target = DIST / page["path"].lstrip("/") / "index.html"
        if not target.exists():
            errors.append(f"missing curated page: {page['path']}")

    for path, parser in parsed.items():
        for tag, key, href in parser.links:
            candidate, fragment = resolve_local(path, href, DIST)
            if candidate is None:
                continue
            if not candidate.exists():
                try:
                    rel_candidate = candidate.relative_to(DIST).as_posix()
                except ValueError:
                    rel_candidate = candidate.as_posix()
                if rel_candidate.startswith(("downloads/fasta/", "downloads/fasta_cds/")) or rel_candidate == "downloads/dataset.db.gz":
                    warnings.append(f"bulk release asset not mirrored: {rel_candidate}")
                else:
                    errors.append(f"{path.relative_to(DIST).as_posix()}: broken {key} {href}")
                continue
            if fragment and candidate in parsed and fragment not in parsed[candidate].ids:
                errors.append(f"{path.relative_to(DIST).as_posix()}: missing fragment {href}")

    redirects = {
        "analysis.html": "research/evidence/",
        "experiments.html": "database/experiments/",
        "solvents.html": "collections/solvent-tolerance/",
        "methods.html": "resources/methods/",
        "downloads.html": "resources/downloads/",
        "api.html": "resources/api/",
    }
    for old, target in redirects.items():
        path = DIST / old
        if not path.exists():
            errors.append(f"missing redirect: {old}")
            continue
        parser = parsed[path]
        if not any(target in value for value in parser.refreshes):
            errors.append(f"{old}: missing meta refresh to {target}")
        if not (DIST / target / "index.html").exists():
            errors.append(f"{old}: redirect target does not exist: {target}")

    search_path = DIST / "assets/search-index.json"
    if not search_path.exists():
        errors.append("missing search index")
    else:
        entries = json.loads(search_path.read_text(encoding="utf-8"))
        if len(entries) < len(pages):
            errors.append("search index does not include every curated page")
        for entry in entries:
            candidate, _ = resolve_local(DIST / "index.html", entry["href"], DIST)
            if candidate is None or not candidate.exists():
                errors.append(f"search index points to missing page: {entry['href']}")

    home = (DIST / "index.html").read_text(encoding="utf-8")
    for key in ("species", "proteins", "experiments", "structures"):
        if f"{stats['metrics'][key]:,}" not in home:
            errors.append(f"homepage is missing canonical metric: {key}")

    manifest = json.loads((DIST / "build-manifest.json").read_text(encoding="utf-8"))
    if manifest["metrics"] != stats["metrics"]:
        errors.append("build manifest metrics differ from release stats")
    base_site = manifest.get("base_site")
    if base_site and Path(base_site).is_absolute():
        errors.append("build manifest exposes an absolute local path")

    if warnings:
        bulk = [warning for warning in warnings if warning.startswith("bulk release asset not mirrored:")]
        other = [warning for warning in warnings if warning not in bulk]
        for warning in other:
            print(f"WARNING: {warning}")
        if bulk:
            print(f"WARNING: {len(bulk)} bulk release assets were not mirrored; navigation and page links were still checked.")
            for warning in bulk[:3]:
                print(f"WARNING: {warning}")
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        print(f"Site validation failed: {len(errors)} error(s) across {len(html_files)} HTML files.")
        return 1
    print(f"Site validation passed: {len(html_files)} HTML files, {len(pages)} curated pages, {len(entries)} search entries.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
