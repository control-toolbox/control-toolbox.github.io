#!/usr/bin/env python3
"""
Generate the citations page of the control-toolbox site.

Two kinds of evidence are collected, and kept apart:

1. Formal citations: works whose bibliography cites one of the `references`
   of `config.yml`, from the citation graphs of OpenAlex and Semantic Scholar.
   They are merged into `citations_db.json` (the list only grows) and shown.
2. Full-text mentions: works whose text names a package or the site (the
   `mentions.terms` of `config.yml`), from the full-text search of OpenAlex
   and HAL. They are not shown until a maintainer accepts them: pending ones
   are written to `candidates.json`, the review queue.

Before a DOI is shown, it is checked to exist (doi.org handle API), once per
DOI. The page is rendered to `docs/citations.md` from the stored metadata
returned by the APIs, never retyped.

Environment variables (optional):
  OPENALEX_API_KEY            raises the OpenAlex daily budget
  SEMANTIC_SCHOLAR_API_KEY    raises the Semantic Scholar rate limit
  GITHUB_STEP_SUMMARY         if set (GitHub Actions), the pending candidates
                              are listed in the job summary

Exit status is non-zero when no citation source could be reached, so that a
scheduled run fails visibly instead of silently leaving the page unchanged.
"""

import argparse
import difflib
import html
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import quote

import requests
import yaml

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))

USER_AGENT = "control-toolbox-citations/1.0 (+https://control-toolbox.org)"
ABSTRACT_MAX_CHARS = 280
MAX_AUTHORS_SHOWN = 6
# Two records with the same first author, years at most one apart and titles
# at least this similar are the same work (a preprint and its published version).
FUZZY_TITLE_RATIO = 0.9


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


def normalize_hal(hal: Optional[str]) -> Optional[str]:
    """hal-01234567v2 or https://hal.science/hal-01234567 -> hal-01234567"""
    if not hal:
        return None
    m = re.search(r"([a-z]+-\d{6,})", str(hal).lower())
    return m.group(1) if m else None


def hal_from_url(url: Optional[str]) -> Optional[str]:
    """The HAL id of a landing page on a HAL portal, if any."""
    m = re.match(r"https?://(?:[a-z0-9-]+\.)*(?:hal\.science|hal\.archives-ouvertes\.fr"
                 r"|hal\.[a-z0-9.-]+\.fr)/([a-z]+-\d{8})(?:v\d+)?(?:[/?#]|$)", (url or "").lower())
    return m.group(1) if m else None


def arxiv_from_doi(doi: Optional[str]) -> Optional[str]:
    """10.48550/arxiv.2510.03932 -> 2510.03932"""
    if doi and doi.startswith("10.48550/arxiv."):
        return doi[len("10.48550/arxiv."):]
    return None


# DOI prefixes of preprint servers and repositories: a DOI of a published
# version (journal, proceedings) wins over them when two records are merged.
PREPRINT_DOI_PREFIXES = (
    "10.48550/",          # arXiv
    "10.5281/zenodo",     # Zenodo
    "10.2139/ssrn",       # SSRN
    "10.21203/rs.",       # Research Square
    "10.20944/preprints", # Preprints.org
    "10.36227/techrxiv",  # TechRxiv
    "10.22541/au.",       # Authorea
    "10.22541/essoar",    # ESS Open Archive
)


def is_preprint_doi(doi: Optional[str]) -> bool:
    return bool(doi) and doi.startswith(PREPRINT_DOI_PREFIXES)


def clean_text(text: Optional[str]) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def truncate(text: str, limit: int = ABSTRACT_MAX_CHARS) -> str:
    text = clean_text(text)
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(".,;:") + " …"


def last_name(author: str) -> str:
    """Lowercase ASCII last name: 'J.-B. Caillau' and 'Jean-Baptiste Caillau' -> 'caillau'."""
    a = unicodedata.normalize("NFKD", author or "").encode("ascii", "ignore").decode()
    if "," in a:  # "Caillau, Jean-Baptiste"
        a = a.split(",", 1)[0]
    else:
        a = (a.split() or [""])[-1]
    return re.sub(r"[^a-z]", "", a.lower())


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class SourceError(Exception):
    pass


def http_get(session: requests.Session, url: str, params: Dict = None,
             headers: Dict = None, retries: int = 6) -> Optional[requests.Response]:
    """GET with backoff on 429 and 5xx. Returns None on 404."""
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
            try:
                wait = float(r.headers.get("Retry-After", delay))
            except ValueError:
                wait = delay
            time.sleep(wait)
            delay *= 2
            continue
        if r.status_code != 200:
            raise SourceError(f"{url}: HTTP {r.status_code} {r.text[:200]}")
        return r
    raise SourceError(f"{url}: no response")


def http_get_json(session: requests.Session, url: str, params: Dict = None,
                  headers: Dict = None) -> Optional[Dict]:
    r = http_get(session, url, params=params, headers=headers)
    return r.json() if r is not None else None


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------

OPENALEX = "https://api.openalex.org"
OPENALEX_SELECT = ("id,doi,display_name,publication_year,authorships,"
                   "primary_location,locations,abstract_inverted_index,type")


def openalex_params() -> Dict:
    key = os.environ.get("OPENALEX_API_KEY")
    return {"api_key": key} if key else {}


def openalex_abstract(inverted: Optional[Dict]) -> str:
    if not inverted:
        return ""
    positions = []
    for word, idx in inverted.items():
        for i in idx:
            positions.append((i, word))
    return " ".join(w for _, w in sorted(positions))


def openalex_record(w: Dict) -> Dict:
    loc = w.get("primary_location") or {}
    source = loc.get("source") or {}
    doi = normalize_doi(w.get("doi"))
    hal = None
    for l in [loc] + (w.get("locations") or []):
        hal = hal or hal_from_url((l or {}).get("landing_page_url"))
    return {
        "title": clean_text(w.get("display_name")),
        "authors": [a["author"]["display_name"] for a in w.get("authorships", [])
                    if a.get("author", {}).get("display_name")],
        "year": w.get("publication_year"),
        "venue": source.get("display_name"),
        "doi": doi,
        "arxiv": arxiv_from_doi(doi),
        "hal": hal,
        "url": loc.get("landing_page_url") or w.get("id"),
        "abstract": openalex_abstract(w.get("abstract_inverted_index")),
    }


def openalex_works(session: requests.Session, filt: str) -> List[Dict]:
    results, cursor = [], "*"
    while cursor:
        page = http_get_json(session, f"{OPENALEX}/works", params=dict(
            openalex_params(), filter=filt, select=OPENALEX_SELECT,
            per_page=200, cursor=cursor))
        if page is None:
            raise SourceError(f"OpenAlex: no result page for {filt}")
        results += [openalex_record(w) for w in page["results"]]
        cursor = page["meta"].get("next_cursor")
        if not page["results"]:
            break
    return results


def fetch_openalex(session: requests.Session, doi: str) -> List[Dict]:
    work = http_get_json(session, f"{OPENALEX}/works/doi:{doi}",
                         params=dict(openalex_params(), select="id"))
    if not work:
        print(f"   OpenAlex: {doi} not indexed")
        return []
    work_id = work["id"].rsplit("/", 1)[-1]
    return openalex_works(session, f"cites:{work_id}")


def fetch_semantic_scholar(session: requests.Session, doi: str) -> List[Dict]:
    base = "https://api.semanticscholar.org/graph/v1"
    headers = {}
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    if key:
        headers["x-api-key"] = key

    results, offset = [], 0
    while offset is not None:
        page = http_get_json(
            session, f"{base}/paper/DOI:{doi}/citations",
            params={"fields": "title,year,venue,externalIds,authors,abstract,url",
                    "limit": 100, "offset": offset},
            headers=headers,
        )
        if page is None:
            print(f"   Semantic Scholar: {doi} not indexed")
            return []
        for c in page.get("data", []):
            p = c.get("citingPaper") or {}
            if not p.get("title"):
                continue
            ext = p.get("externalIds") or {}
            d = normalize_doi(ext.get("DOI"))
            results.append({
                "title": clean_text(p.get("title")).rstrip("*").strip(),
                "authors": [a["name"] for a in p.get("authors", []) if a.get("name")],
                "year": p.get("year"),
                "venue": p.get("venue") or None,
                "doi": d,
                "arxiv": ext.get("ArXiv") or arxiv_from_doi(d),
                "url": p.get("url"),
                "abstract": p.get("abstract") or "",
            })
        offset = page.get("next")
        time.sleep(1.1)  # stay under the unauthenticated rate limit
    return results


# Formal citations of a reference DOI.
CITATION_SOURCES = {
    "openalex": fetch_openalex,
    "semanticscholar": fetch_semantic_scholar,
}


HAL_DOC_TYPES = {
    "ART": "Journal article", "COMM": "Conference paper", "THESE": "PhD thesis",
    "HDR": "Habilitation thesis", "MEM": "Master thesis", "REPORT": "Report",
    "COUV": "Book chapter", "OUV": "Book", "POSTER": "Poster",
    "UNDEFINED": "Preprint", "PREPRINT": "Preprint", "LECTURE": "Lecture notes",
}


def mention_openalex(session: requests.Session, term: str) -> List[Dict]:
    return openalex_works(session, f'fulltext.search:"{term}"')


def mention_hal(session: requests.Session, term: str) -> List[Dict]:
    fields = ("halId_s,doiId_s,arxivId_s,title_s,authFullName_s,producedDateY_i,"
              "docType_s,uri_s,journalTitle_s,conferenceTitle_s,abstract_s")
    results, start, rows = [], 0, 100
    while True:
        page = http_get_json(session, "https://api.archives-ouvertes.fr/search/", params={
            "q": f'text_fulltext:"{term}"', "wt": "json", "fl": fields,
            "rows": rows, "start": start, "sort": "docid asc"})
        if page is None:
            raise SourceError("HAL: no result page")
        docs = page["response"]["docs"]
        for d in docs:
            doi = normalize_doi(d.get("doiId_s"))
            doc_type = d.get("docType_s")
            results.append({
                "title": clean_text((d.get("title_s") or [""])[0]),
                "authors": d.get("authFullName_s") or [],
                "year": d.get("producedDateY_i"),
                "venue": d.get("journalTitle_s") or d.get("conferenceTitle_s")
                         or HAL_DOC_TYPES.get(doc_type),
                "doi": doi,
                "arxiv": d.get("arxivId_s") or arxiv_from_doi(doi),
                "hal": normalize_hal(d.get("halId_s")),
                "url": d.get("uri_s"),
                "abstract": clean_text((d.get("abstract_s") or [""])[0]),
                "hal_type": doc_type,
            })
        start += rows
        if start >= page["response"]["numFound"] or not docs:
            return results


# Full-text mentions of a term (a package name, the site URL).
MENTION_SOURCES = {
    "openalex-fulltext": mention_openalex,
    "hal-fulltext": mention_hal,
}


def doi_exists(session: requests.Session, doi: str) -> bool:
    """True if the DOI is registered (any agency: Crossref, DataCite, ...)."""
    url = f"https://doi.org/api/handles/{quote(doi, safe='/')}"
    r = http_get(session, url)
    if r is None:
        return False
    try:
        return r.json().get("responseCode") == 1
    except ValueError:
        raise SourceError(f"{url}: answer is not JSON")


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------

FIELDS = ("title", "authors", "year", "venue", "doi", "arxiv", "hal", "url", "abstract")


def identity_keys(entry: Dict) -> List[str]:
    keys = []
    if entry.get("doi"):
        keys.append("doi:" + entry["doi"])
    if entry.get("arxiv"):
        keys.append("arxiv:" + entry["arxiv"])
    if entry.get("hal"):
        keys.append("hal:" + entry["hal"])
    t = normalize_title(entry.get("title"))
    if t:
        keys.append("title:" + t)
    return keys


ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"}


def title_markers(title: str) -> set:
    """Numbers and roman numerals of a title ('Part II', 'Volume 2')."""
    return {t for t in re.findall(r"[a-z0-9]+", (title or "").lower())
            if t.isdigit() or t in ROMAN}


def same_work_fuzzy(a: Dict, b: Dict) -> bool:
    """Same first author, years at most one apart, close titles.

    Collapses a preprint into its published version, whose title often changes
    slightly. Never merges two records with different ids of the same kind
    (arXiv, HAL), two different DOIs unless exactly one is a preprint DOI, nor
    titles that differ by a number ('Part I' and 'Part II')."""
    if not (a.get("authors") and b.get("authors") and a.get("year") and b.get("year")):
        return False
    if abs(int(a["year"]) - int(b["year"])) > 1:
        return False
    la, lb = last_name(a["authors"][0]), last_name(b["authors"][0])
    if not la or la != lb:
        return False
    for k in ("arxiv", "hal"):
        if a.get(k) and b.get(k) and a[k] != b[k]:
            return False
    da, db_ = a.get("doi"), b.get("doi")
    if da and db_ and da != db_ and is_preprint_doi(da) == is_preprint_doi(db_):
        return False
    ta, tb = normalize_title(a.get("title")), normalize_title(b.get("title"))
    if len(ta) < 20 or len(tb) < 20:
        return False
    if title_markers(a.get("title")) != title_markers(b.get("title")):
        return False
    return difflib.SequenceMatcher(None, ta, tb).ratio() >= FUZZY_TITLE_RATIO


def merge_into(target: Dict, new: Dict, source: Optional[str], ref_key: Optional[str]):
    """Merge a freshly fetched record into an existing entry."""
    # A published DOI wins over a preprint/Zenodo DOI.
    if new.get("doi") and (not target.get("doi")
                           or (is_preprint_doi(target["doi"]) and not is_preprint_doi(new["doi"]))):
        if target.get("doi") and arxiv_from_doi(target["doi"]):
            target["arxiv"] = target.get("arxiv") or arxiv_from_doi(target["doi"])
        target["doi"] = new["doi"]
        if new.get("title"):
            target["title"] = new["title"]
        if new.get("venue"):
            target["venue"] = new["venue"]
        if new.get("year"):
            target["year"] = new["year"]
    for field in ("arxiv", "hal", "venue", "year", "url"):
        if not target.get(field) and new.get(field):
            target[field] = new[field]
    if len(new.get("authors") or []) > len(target.get("authors") or []):
        target["authors"] = new["authors"]
    if len(new.get("abstract") or "") > len(target.get("abstract") or ""):
        target["abstract"] = new["abstract"]
    target.setdefault("sources", [])
    if source and source not in target["sources"]:
        target["sources"].append(source)
        target["sources"].sort()
    target.setdefault("cites", [])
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
        for e in self.entries:
            if same_work_fuzzy(e, record):
                return e
        return None

    def add(self, record: Dict, source: Optional[str], ref_key: Optional[str],
            today: str, extra: Dict = None) -> bool:
        """Add or merge a record. Returns True if it is a new entry."""
        existing = self.find(record)
        if existing:
            merge_into(existing, record, source, ref_key)
            self._index(existing)
            return False
        entry = {f: record.get(f) for f in FIELDS}
        entry["authors"] = entry["authors"] or []
        entry["abstract"] = entry["abstract"] or ""
        entry["cites"] = [ref_key] if ref_key else []
        entry["sources"] = [source] if source else []
        entry["first_seen"] = record.get("first_seen") or today
        entry.update(extra or {})
        self.entries.append(entry)
        self._index(entry)
        return True


def load_json(path: str) -> List[Dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, entries: List[Dict]):
    entries = sorted(entries, key=lambda e: (-(e.get("year") or 0), normalize_title(e["title"])))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")


def matches(entry: Dict, selector: Dict) -> bool:
    """True if the entry has the DOI, arXiv id, HAL id or title given by the selector."""
    if selector.get("doi") and normalize_doi(selector["doi"]) == entry.get("doi"):
        return True
    if selector.get("arxiv") and str(selector["arxiv"]) == entry.get("arxiv"):
        return True
    if selector.get("hal") and normalize_hal(selector["hal"]) == entry.get("hal"):
        return True
    return bool(selector.get("title")) and \
        normalize_title(selector["title"]) == normalize_title(entry.get("title"))


def is_excluded(entry: Dict, config: Dict, reference_dois: set) -> bool:
    excl = config.get("exclude") or {}
    if entry.get("doi") and (entry["doi"] in reference_dois
                             or entry["doi"] in {normalize_doi(d) for d in excl.get("dois") or []}):
        return True
    if entry.get("arxiv") and entry["arxiv"] in {str(a) for a in excl.get("arxiv") or []}:
        return True
    if entry.get("hal") and entry["hal"] in {normalize_hal(h) for h in excl.get("hal") or []}:
        return True
    t = normalize_title(entry.get("title"))
    return t in {normalize_title(x) for x in excl.get("titles") or []}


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
# Full-text mentions: review queue
# --------------------------------------------------------------------------

def process_mentions(db: CitationDB, candidates: CitationDB, config: Dict,
                     reference_dois: set, today: str) -> int:
    """Move the accepted candidates into the database; drop from the queue those
    that are now in the database or excluded. Returns the number accepted."""
    mentions = config.get("mentions") or {}
    ref_keys = {r["key"] for r in config["references"]}
    accepted = 0
    keep = []
    for c in candidates.entries:
        if is_excluded(c, config, reference_dois):
            continue
        rule = next((a for a in mentions.get("accept") or [] if matches(c, a)), None)
        if rule is None:
            entry = db.find(c)
            if entry:
                # also found as a formal citation (or accepted earlier): add the
                # identifiers and sources of the mention, not its "cites"
                for s in c.get("sources") or [None]:
                    merge_into(entry, {f: c.get(f) for f in FIELDS}, s, None)
                db._index(entry)
            else:
                keep.append(c)
            continue
        cites = rule.get("cites") or c.get("suggested_cites") or []
        unknown = set(cites) - ref_keys
        if unknown:
            print(f"⚠️  Accepted mention {rule}: unknown reference key(s) {sorted(unknown)}")
        cites = [k for k in cites if k in ref_keys]
        record = {f: c.get(f) for f in FIELDS}
        record["first_seen"] = c.get("first_seen")
        for k in cites or [None]:
            db.add(record, None, k, today)
        entry = db.find(record)
        for s in c.get("sources") or []:
            merge_into(entry, {}, s, None)
        accepted += 1
    for rule in mentions.get("accept") or []:
        if not any(matches(e, rule) for e in db.entries + candidates.entries):
            print(f"⚠️  Accepted mention matches no candidate: {rule}")
    candidates.entries[:] = keep
    return accepted


def add_mention(candidates: CitationDB, record: Dict, source: str, term: Dict, today: str):
    """Add a mention to the queue, recording where and for which term it was found."""
    found = f"{source}: {term['text']}"
    existing = candidates.find(record)
    if existing:
        merge_into(existing, record, source, None)
        candidates._index(existing)
        if found not in existing["found_by"]:
            existing["found_by"] = sorted(existing["found_by"] + [found])
        if term.get("cites") and term["cites"] not in existing["suggested_cites"]:
            existing["suggested_cites"] = sorted(existing["suggested_cites"] + [term["cites"]])
        return
    candidates.add(record, source, None, today, extra={
        "found_by": [found],
        "suggested_cites": [term["cites"]] if term.get("cites") else [],
        "hal_type": record.get("hal_type"),
    })


def write_candidates_report(candidates: List[Dict], path: Optional[str]):
    if not path:
        return
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"## Citations: {len(candidates)} full-text mention(s) to review\n\n")
        if not candidates:
            return
        f.write("Accept a work under `mentions.accept` of `scripts/citations/config.yml` "
                "(it is then shown), or reject it under `exclude`. "
                "See `scripts/citations/CONFIGURATION.md`.\n\n")
        f.write("| Year | Title | Ids | Found by |\n|---|---|---|---|\n")
        for c in candidates:
            ids = ", ".join(x for x in [
                c.get("doi") and f"doi: {c['doi']}", c.get("arxiv") and f"arxiv: {c['arxiv']}",
                c.get("hal") and f"hal: {c['hal']}"] if x)
            title = c["title"].replace("|", "\\|")
            f.write(f"| {c.get('year') or ''} | {title} | {ids} | {'; '.join(c['found_by'])} |\n")
        f.write("\n")


# --------------------------------------------------------------------------
# Verification gate
# --------------------------------------------------------------------------

def verify_dois(session: requests.Session, entries: List[Dict]) -> int:
    """Check, once per DOI, that the DOI of each entry is registered.

    Records the checked DOI in `doi_checked`; a DOI that does not exist gets
    `doi_invalid: true` and is not shown. A network failure leaves the entry
    unchecked, to be retried at the next run. Returns the number of invalid DOIs."""
    invalid = 0
    for e in entries:
        if not e.get("doi") or e.get("doi_checked") == e["doi"]:
            continue
        try:
            ok = doi_exists(session, e["doi"])
        except SourceError as err:
            print(f"   ⚠️  DOI check postponed: {err}")
            continue
        e["doi_checked"] = e["doi"]
        if ok:
            e.pop("doi_invalid", None)
        else:
            e["doi_invalid"] = True
            invalid += 1
            print(f"   ❌ DOI not registered, not shown: {e['doi']} ({e['title'][:60]})")
    return invalid


def doi_verified(e: Dict) -> bool:
    return bool(e.get("doi")) and e.get("doi_checked") == e["doi"] and not e.get("doi_invalid")


def shown_doi(e: Dict) -> Optional[str]:
    """The DOI to display: checked to be registered, and not an arXiv DOI.
    An unchecked DOI (offline run, doi.org unreachable) waits for the next
    online run."""
    if doi_verified(e) and not arxiv_from_doi(e["doi"]):
        return e["doi"]
    return None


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
    if shown_doi(e):
        return "https://doi.org/" + e["doi"]
    if e.get("arxiv"):
        return "https://arxiv.org/abs/" + e["arxiv"]
    if e.get("hal"):
        return "https://hal.science/" + e["hal"]
    url = e.get("url") or ""
    if e.get("doi") and not doi_verified(e) and e["doi"] in url.lower():
        return ""  # a doi.org link not (yet) checked
    return url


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
    if shown_doi(e):
        links.append(f'<a href="https://doi.org/{esc(e["doi"])}" target="_blank" rel="noopener">doi:{esc(e["doi"])}</a>')
    if e.get("arxiv"):
        links.append(f'<a href="https://arxiv.org/abs/{esc(e["arxiv"])}" target="_blank" rel="noopener">arXiv:{esc(e["arxiv"])}</a>')
    if e.get("hal"):
        links.append(f'<a href="https://hal.science/{esc(e["hal"])}" target="_blank" rel="noopener">HAL:{esc(e["hal"])}</a>')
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
                '<a href="https://openalex.org" target="_blank" rel="noopener">OpenAlex</a>, '
                '<a href="https://www.semanticscholar.org" target="_blank" rel="noopener">Semantic Scholar</a> and '
                '<a href="https://hal.science" target="_blank" rel="noopener">HAL</a>, '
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
    parser.add_argument("--candidates", default=os.path.join(SCRIPT_DIR, "candidates.json"))
    parser.add_argument("--output", default=os.path.join(PROJECT_ROOT, "docs", "citations.md"))
    parser.add_argument("--offline", action="store_true",
                        help="do not query the APIs: apply config.yml to the stored "
                             "database and queue, and re-render the page")
    args = parser.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    for r in config["references"]:
        r["doi"] = normalize_doi(r["doi"])
        r["aliases"] = [normalize_doi(d) for d in r.get("aliases") or []]
    reference_dois = {d for r in config["references"] for d in [r["doi"]] + r["aliases"]}
    terms = (config.get("mentions") or {}).get("terms") or []

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    db = CitationDB(load_json(args.db))
    candidates = CitationDB(load_json(args.candidates))
    n_before = len(db.entries)

    for m in config.get("manual") or []:
        m = dict(m)
        m["doi"] = normalize_doi(m.get("doi"))
        m["hal"] = normalize_hal(m.get("hal"))
        cites = m.pop("cites", None) or []
        for k in cites or [None]:
            db.add(m, "manual", k, today)

    failures, successes = [], 0
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    if not args.offline:
        # 1. Formal citations: shown.
        for ref in config["references"]:
            for doi in [ref["doi"]] + ref["aliases"]:
                for name, fetch in CITATION_SOURCES.items():
                    print(f"🔍 {name}: works citing {doi} ...")
                    try:
                        records = fetch(session, doi)
                    except SourceError as e:
                        print(f"   ⚠️  {e}")
                        failures.append(f"{name} ({doi})")
                        continue
                    successes += 1
                    new = sum(db.add(r, name, ref["key"], today) for r in records if r.get("title"))
                    print(f"   {len(records)} found, {new} new")

        # 2. Full-text mentions: queued for review.
        for term in terms:
            for name, fetch in MENTION_SOURCES.items():
                print(f"🔎 {name}: works mentioning \"{term['text']}\" ...")
                try:
                    records = fetch(session, term["text"])
                except SourceError as e:
                    print(f"   ⚠️  {e}")
                    failures.append(f"{name} ({term['text']})")
                    continue
                for r in records:
                    if r.get("title"):
                        add_mention(candidates, r, name, term, today)
                print(f"   {len(records)} found")

    accepted = process_mentions(db, candidates, config, reference_dois, today)

    if not args.offline:
        print("🔐 Checking that the DOIs exist ...")
        invalid = verify_dois(session, [e for e in db.entries
                                        if not is_excluded(e, config, reference_dois)])
        print(f"   {invalid} invalid DOI(s)")

    save_json(args.db, db.entries)
    save_json(args.candidates, candidates.entries)
    shown = apply_overrides(
        [e for e in db.entries if not is_excluded(e, config, reference_dois)], config)
    unchecked = [e for e in shown if e.get("doi") and e.get("doi_checked") != e["doi"]]
    if unchecked:
        print(f"⚠️  {len(unchecked)} DOI(s) not checked yet, not shown until the next online run:")
        for e in unchecked:
            print(f"   - {e['doi']} ({e['title'][:60]})")
    print(f"\n📚 {len(db.entries)} works in database ({len(db.entries) - n_before} new, "
          f"{accepted} accepted from mentions), {len(shown)} shown")
    print(f"📝 {len(candidates.entries)} full-text mention(s) awaiting review in {args.candidates}")
    for c in candidates.entries:
        print(f"   - {c.get('year')} {c['title'][:80]}  [{'; '.join(c['found_by'])}]")
    write_candidates_report(candidates.entries, os.environ.get("GITHUB_STEP_SUMMARY"))
    generate_page(shown, config, args.output)

    if failures:
        print(f"⚠️  Failed sources: {', '.join(failures)}")
    if not args.offline and successes == 0:
        print("❌ No citation source could be reached.")
        sys.exit(1)


if __name__ == "__main__":
    main()
