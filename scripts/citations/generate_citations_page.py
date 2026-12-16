#!/usr/bin/env python3
"""
Generate the citations page of the control-toolbox site.

Works citing the references listed in `config.yml` are collected from open
bibliographic APIs (OpenAlex and Semantic Scholar), merged with the works
already known in `citations_db.json` (the list only grows), and rendered to
`docs/citations.md`.

Environment variables (optional):
  OPENALEX_API_KEY            raises the OpenAlex daily budget
  SEMANTIC_SCHOLAR_API_KEY    raises the Semantic Scholar rate limit

Exit status is non-zero when no source could be reached, so that a scheduled
run fails visibly instead of silently leaving the page unchanged.
"""

import argparse
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import requests
import yaml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))

USER_AGENT = "control-toolbox-citations/1.0 (+https://control-toolbox.org)"
ABSTRACT_MAX_CHARS = 280
MAX_AUTHORS_SHOWN = 6


# --------------------------------------------------------------------------
# Normalisation helpers
# --------------------------------------------------------------------------

def normalize_title(title: str) -> str:
    """Lowercase and keep only alphanumeric characters."""
    return re.sub(r"[^a-z0-9]", "", (title or "").lower())


def normalize_doi(doi: Optional[str]) -> Optional[str]:
    if not doi:
        return None
    doi = doi.strip().lower()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi)
    doi = re.sub(r"^doi:", "", doi)
    return doi or None


def arxiv_from_doi(doi: Optional[str]) -> Optional[str]:
    """10.48550/arxiv.2510.03932 -> 2510.03932"""
    if doi and doi.startswith("10.48550/arxiv."):
        return doi[len("10.48550/arxiv."):]
    return None


def is_preprint_doi(doi: Optional[str]) -> bool:
    return bool(doi) and (doi.startswith("10.48550/") or doi.startswith("10.5281/zenodo"))


def clean_text(text: Optional[str]) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def truncate(text: str, limit: int = ABSTRACT_MAX_CHARS) -> str:
    text = clean_text(text)
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(".,;:") + " …"


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class SourceError(Exception):
    pass


def http_get_json(session: requests.Session, url: str, params: Dict = None,
                  headers: Dict = None, retries: int = 6) -> Dict:
    """GET a JSON document, retrying with backoff on 429 and 5xx."""
    delay = 2.0
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, headers=headers, timeout=30)
        except requests.RequestException as e:
            if attempt == retries - 1:
                raise SourceError(f"{url}: {e}")
            time.sleep(delay)
            delay *= 2
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 429 or r.status_code >= 500:
            if attempt == retries - 1:
                raise SourceError(f"{url}: HTTP {r.status_code}")
            wait = float(r.headers.get("Retry-After", delay))
            time.sleep(wait)
            delay *= 2
            continue
        if r.status_code != 200:
            raise SourceError(f"{url}: HTTP {r.status_code} {r.text[:200]}")
        return r.json()
    raise SourceError(f"{url}: no response")


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------

def openalex_abstract(inverted: Optional[Dict]) -> str:
    if not inverted:
        return ""
    positions = []
    for word, idx in inverted.items():
        for i in idx:
            positions.append((i, word))
    return " ".join(w for _, w in sorted(positions))


def fetch_openalex(session: requests.Session, ref: Dict) -> List[Dict]:
    base = "https://api.openalex.org"
    params = {}
    key = os.environ.get("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key

    work = http_get_json(session, f"{base}/works/doi:{ref['doi']}",
                         params=dict(params, select="id"))
    if not work:
        print(f"   OpenAlex: {ref['doi']} not indexed")
        return []
    work_id = work["id"].rsplit("/", 1)[-1]

    results, cursor = [], "*"
    while cursor:
        page = http_get_json(session, f"{base}/works", params=dict(
            params,
            filter=f"cites:{work_id}",
            select="id,doi,display_name,publication_year,authorships,"
                   "primary_location,abstract_inverted_index,type",
            per_page=200,
            cursor=cursor,
        ))
        for w in page["results"]:
            loc = w.get("primary_location") or {}
            source = loc.get("source") or {}
            doi = normalize_doi(w.get("doi"))
            results.append({
                "title": clean_text(w.get("display_name")),
                "authors": [a["author"]["display_name"] for a in w.get("authorships", [])
                            if a.get("author", {}).get("display_name")],
                "year": w.get("publication_year"),
                "venue": source.get("display_name"),
                "doi": doi,
                "arxiv": arxiv_from_doi(doi),
                "url": loc.get("landing_page_url") or w.get("id"),
                "abstract": openalex_abstract(w.get("abstract_inverted_index")),
            })
        cursor = page["meta"].get("next_cursor")
        if not page["results"]:
            break
    return results


def fetch_semantic_scholar(session: requests.Session, ref: Dict) -> List[Dict]:
    base = "https://api.semanticscholar.org/graph/v1"
    headers = {}
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    if key:
        headers["x-api-key"] = key

    results, offset = [], 0
    while offset is not None:
        page = http_get_json(
            session, f"{base}/paper/DOI:{ref['doi']}/citations",
            params={"fields": "title,year,venue,externalIds,authors,abstract,url",
                    "limit": 100, "offset": offset},
            headers=headers,
        )
        if page is None:
            print(f"   Semantic Scholar: {ref['doi']} not indexed")
            return []
        for c in page.get("data", []):
            p = c.get("citingPaper") or {}
            if not p.get("title"):
                continue
            ext = p.get("externalIds") or {}
            doi = normalize_doi(ext.get("DOI"))
            arxiv = ext.get("ArXiv") or arxiv_from_doi(doi)
            results.append({
                "title": clean_text(p.get("title")).rstrip("*").strip(),
                "authors": [a["name"] for a in p.get("authors", []) if a.get("name")],
                "year": p.get("year"),
                "venue": p.get("venue") or None,
                "doi": doi,
                "arxiv": arxiv,
                "url": p.get("url"),
                "abstract": p.get("abstract") or "",
            })
        offset = page.get("next")
        time.sleep(1.1)  # stay under the unauthenticated rate limit
    return results


SOURCES = {
    "openalex": fetch_openalex,
    "semanticscholar": fetch_semantic_scholar,
}


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------

def identity_keys(entry: Dict) -> List[str]:
    keys = []
    if entry.get("doi"):
        keys.append("doi:" + entry["doi"])
    if entry.get("arxiv"):
        keys.append("arxiv:" + entry["arxiv"])
    t = normalize_title(entry.get("title"))
    if t:
        keys.append("title:" + t)
    return keys


def merge_into(target: Dict, new: Dict, source: str, ref_key: Optional[str]):
    """Merge a freshly fetched record into an existing entry."""
    # A published DOI wins over a preprint/Zenodo DOI.
    if new.get("doi") and (not target.get("doi")
                           or (is_preprint_doi(target["doi"]) and not is_preprint_doi(new["doi"]))):
        if target.get("doi") and arxiv_from_doi(target["doi"]):
            target["arxiv"] = target.get("arxiv") or arxiv_from_doi(target["doi"])
        target["doi"] = new["doi"]
        if new.get("venue"):
            target["venue"] = new["venue"]
        if new.get("year"):
            target["year"] = new["year"]
    for field in ("arxiv", "venue", "year", "url"):
        if not target.get(field) and new.get(field):
            target[field] = new[field]
    if len(new.get("authors") or []) > len(target.get("authors") or []):
        target["authors"] = new["authors"]
    if len(new.get("abstract") or "") > len(target.get("abstract") or ""):
        target["abstract"] = new["abstract"]
    if source not in target["sources"]:
        target["sources"].append(source)
        target["sources"].sort()
    if ref_key and ref_key not in target["cites"]:
        target["cites"].append(ref_key)
        target["cites"].sort()


class CitationDB:
    def __init__(self, entries: List[Dict]):
        self.entries = entries
        self.index: Dict[str, Dict] = {}
        for e in entries:
            self._index(e)

    def _index(self, entry: Dict):
        for k in identity_keys(entry):
            self.index.setdefault(k, entry)

    def find(self, record: Dict) -> Optional[Dict]:
        for k in identity_keys(record):
            if k in self.index:
                return self.index[k]
        return None

    def add(self, record: Dict, source: str, ref_key: Optional[str], today: str) -> bool:
        """Add or merge a record. Returns True if it is a new entry."""
        existing = self.find(record)
        if existing:
            merge_into(existing, record, source, ref_key)
            self._index(existing)
            return False
        entry = {
            "title": record["title"],
            "authors": record.get("authors") or [],
            "year": record.get("year"),
            "venue": record.get("venue"),
            "doi": record.get("doi"),
            "arxiv": record.get("arxiv"),
            "url": record.get("url"),
            "abstract": record.get("abstract") or "",
            "cites": [ref_key] if ref_key else [],
            "sources": [source],
            "first_seen": today,
        }
        self.entries.append(entry)
        self._index(entry)
        return True


def load_db(path: str) -> List[Dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_db(path: str, entries: List[Dict]):
    entries = sorted(entries, key=lambda e: (-(e.get("year") or 0), normalize_title(e["title"])))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")


def is_excluded(entry: Dict, config: Dict, reference_dois: set) -> bool:
    excl = config.get("exclude") or {}
    if entry.get("doi") and (entry["doi"] in reference_dois
                             or entry["doi"] in {normalize_doi(d) for d in excl.get("dois") or []}):
        return True
    if entry.get("arxiv") and entry["arxiv"] in (excl.get("arxiv") or []):
        return True
    t = normalize_title(entry.get("title"))
    return t in {normalize_title(x) for x in excl.get("titles") or []}


def matches(entry: Dict, selector: Dict) -> bool:
    """True if the entry has the DOI, arXiv id or title given by the selector."""
    if selector.get("doi") and normalize_doi(selector["doi"]) == entry.get("doi"):
        return True
    if selector.get("arxiv") and str(selector["arxiv"]) == entry.get("arxiv"):
        return True
    return bool(selector.get("title")) and \
        normalize_title(selector["title"]) == normalize_title(entry.get("title"))


def apply_overrides(entries: List[Dict], config: Dict) -> List[Dict]:
    """Return copies of the entries with the `cites` overrides of config.yml applied."""
    overrides = config.get("overrides") or []
    ref_keys = {r["key"] for r in config["references"]}
    for o in overrides:
        unknown = set(o.get("cites") or []) - ref_keys
        if unknown:
            print(f"⚠️  Override {o}: unknown reference key(s) {sorted(unknown)}")
    result = []
    for e in entries:
        e = dict(e)
        for o in overrides:
            if "cites" in o and matches(e, o):
                e["cites"] = sorted(k for k in o["cites"] if k in ref_keys)
        result.append(e)
    for o in overrides:
        if not any(matches(e, o) for e in entries):
            print(f"⚠️  Override matches no citation: {o}")
    return result


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def esc(text) -> str:
    return html.escape(str(text), quote=True)


def format_authors(authors: List[str]) -> str:
    if not authors:
        return ""
    if len(authors) > MAX_AUTHORS_SHOWN:
        return ", ".join(authors[:MAX_AUTHORS_SHOWN - 1]) + ", et al."
    return ", ".join(authors)


def primary_url(e: Dict) -> str:
    if e.get("doi") and not arxiv_from_doi(e["doi"]):
        return "https://doi.org/" + e["doi"]
    if e.get("arxiv"):
        return "https://arxiv.org/abs/" + e["arxiv"]
    return e.get("url") or ""


def render_entry(f, e: Dict, refs_by_key: Dict[str, Dict]):
    f.write('<div class="citation-item">\n')
    url = primary_url(e)
    title = esc(e["title"])
    if url:
        f.write(f'<h3 class="citation-title"><a class="no-icon" href="{esc(url)}" target="_blank" rel="noopener">{title}</a></h3>\n')
    else:
        f.write(f'<h3 class="citation-title">{title}</h3>\n')

    authors = format_authors(e.get("authors") or [])
    if authors:
        f.write(f'<p class="citation-authors">{esc(authors)}</p>\n')

    meta = []
    if e.get("venue") and not e["venue"].lower().startswith("arxiv"):
        meta.append(f'<em>{esc(e["venue"])}</em>')
    elif e.get("arxiv"):
        meta.append("<em>arXiv preprint</em>")
    if e.get("year"):
        meta.append(esc(e["year"]))
    links = []
    if e.get("doi") and not arxiv_from_doi(e["doi"]):
        links.append(f'<a href="https://doi.org/{esc(e["doi"])}" target="_blank" rel="noopener">doi:{esc(e["doi"])}</a>')
    if e.get("arxiv"):
        links.append(f'<a href="https://arxiv.org/abs/{esc(e["arxiv"])}" target="_blank" rel="noopener">arXiv:{esc(e["arxiv"])}</a>')
    if meta or links:
        f.write('<p class="citation-meta">' + " · ".join(meta + links) + "</p>\n")

    abstract = truncate(e.get("abstract") or "")
    if abstract:
        f.write(f'<p class="citation-snippet">{esc(abstract)}</p>\n')

    # tags in the order of the references in config.yml
    cites = [r["label"] for k, r in refs_by_key.items() if k in e.get("cites", [])]
    if cites:
        tags = "".join(f'<span class="citation-tag">{esc(c)}</span>' for c in cites)
        f.write(f'<p class="citation-tags">Cites: {tags}</p>\n')
    f.write("</div>\n")


def generate_page(entries: List[Dict], config: Dict, output_file: str):
    refs = config["references"]
    refs_by_key = {r["key"]: r for r in refs}
    now = datetime.now(timezone.utc)

    by_year: Dict[object, List[Dict]] = {}
    for e in entries:
        by_year.setdefault(e.get("year") or "Undated", []).append(e)
    years = sorted([y for y in by_year if y != "Undated"], reverse=True)
    if "Undated" in by_year:
        years.append("Undated")

    with open(output_file, "w", encoding="utf-8") as f:
        # The menu "On this page" on the right lists the years: the h2, which need an id.
        f.write("---\ntitle: Citations\npageClass: ct-wide-page\n---\n\n")
        f.write('<div class="citations-page">\n\n')

        f.write('<div class="citations-header">\n<h1>Citations</h1>\n')
        names = [pkg["name"] for pkg in config.get("packages") or []]
        f.write(f'<p class="subtitle">{len(entries)} works citing {esc(" or ".join(names))}</p>\n')
        f.write(f'<p class="last-update">Last updated: {now.strftime("%B %d, %Y")}</p>\n')
        f.write("</div>\n\n")

        # "To cite" box: a link to the citing section of each documentation (reference
        # and BibTeX entry, kept up to date there). Same site: same tab. target="_self"
        # keeps the VitePress router from intercepting the click (same origin, but a page
        # outside this site: it would show its 404).
        links = " · ".join(f'<a href="{esc(pkg["cite"])}" target="_self">{esc(pkg["name"])}</a>'
                           for pkg in config.get("packages") or [])
        f.write('<div class="info-box">\n')
        f.write('<p>To cite the packages, see the reference and the BibTeX entry given in '
                f'their documentation: {links}.</p>\n')
        f.write("</div>\n\n")

        for y in years:
            items = sorted(by_year[y], key=lambda e: normalize_title(e["title"]))
            f.write('<div class="citations-section">\n')
            f.write(f'<h2 id="year-{esc(str(y).lower())}">{esc(y)} <span class="citations-count">({len(items)})</span></h2>\n')
            f.write('<div class="citations-list">\n')
            for e in items:
                render_entry(f, e, refs_by_key)
            f.write("</div>\n</div>\n\n")

        f.write('<p class="generated-note">Automatically generated from '
                '<a href="https://openalex.org" target="_blank" rel="noopener">OpenAlex</a> and '
                '<a href="https://www.semanticscholar.org" target="_blank" rel="noopener">Semantic Scholar</a>, '
                'with entries previously collected from Google Scholar. '
                'Missing a paper? Open an issue on '
                '<a href="https://github.com/control-toolbox/control-toolbox.github.io/issues" target="_blank" rel="noopener">GitHub</a>.</p>\n\n')
        f.write("</div>\n")
    print(f"✅ Web page generated: {output_file}")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=os.path.join(SCRIPT_DIR, "config.yml"))
    parser.add_argument("--db", default=os.path.join(SCRIPT_DIR, "citations_db.json"))
    parser.add_argument("--output", default=os.path.join(PROJECT_ROOT, "docs", "citations.md"))
    parser.add_argument("--offline", action="store_true",
                        help="do not query the APIs, only re-render the page from the database")
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    for r in config["references"]:
        r["doi"] = normalize_doi(r["doi"])
    reference_dois = {r["doi"] for r in config["references"]}

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    db = CitationDB(load_db(args.db))
    n_before = len(db.entries)

    for m in config.get("manual") or []:
        m = dict(m)
        m["doi"] = normalize_doi(m.get("doi"))
        cites = m.pop("cites", None) or []
        db.add(m, "manual", cites[0] if cites else None, today)
        for k in cites[1:]:
            db.add(m, "manual", k, today)

    failures, successes = [], 0
    if not args.offline:
        session = requests.Session()
        session.headers["User-Agent"] = USER_AGENT
        for ref in config["references"]:
            for name, fetch in SOURCES.items():
                print(f"🔍 {name}: works citing {ref['doi']} ...")
                try:
                    records = fetch(session, ref)
                except SourceError as e:
                    print(f"   ⚠️  {e}")
                    failures.append(f"{name} ({ref['doi']})")
                    continue
                successes += 1
                new = sum(db.add(r, name, ref["key"], today) for r in records if r.get("title"))
                print(f"   {len(records)} found, {new} new")

    save_db(args.db, db.entries)
    shown = apply_overrides(
        [e for e in db.entries if not is_excluded(e, config, reference_dois)], config)
    print(f"\n📚 {len(db.entries)} works in database ({len(db.entries) - n_before} new), {len(shown)} shown")
    generate_page(shown, config, args.output)

    if failures:
        print(f"⚠️  Failed sources: {', '.join(failures)}")
    if not args.offline and successes == 0:
        print("❌ No source could be reached.")
        sys.exit(1)


if __name__ == "__main__":
    main()
