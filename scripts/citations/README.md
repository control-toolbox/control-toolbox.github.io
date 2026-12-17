# Citations page

Generates [docs/citations.md](../../docs/citations.md), served at
<https://control-toolbox.org/citations>: the list of works citing
OptimalControl.jl or OptimalControlProblems.jl.

API keys and all `config.yml` options are documented in
[CONFIGURATION.md](CONFIGURATION.md).

## How it works

1. [config.yml](config.yml) is the fixed seed list: the exact DOIs of the
   references to track (the Zenodo concept DOIs of the software, the JOSS
   paper DOI), never guessed by a title search; plus manual additions,
   exclusions and the full-text terms below.
2. [generate_citations_page.py](generate_citations_page.py) collects two kinds
   of evidence and keeps them apart:
   - **Formal citations** (high precision, shown on the page): the works whose
     bibliography cites a reference, from the citation graphs of
     [OpenAlex](https://openalex.org) (`cites:` filter) and
     [Semantic Scholar](https://www.semanticscholar.org) (`/citations`).
   - **Full-text mentions** (to review, not shown): the works whose text names
     a package or the site (`OptimalControl.jl`, `control-toolbox.org`, ...),
     even only in a footnote, from the full-text search of OpenAlex and
     [HAL](https://hal.science). They wait in
     [candidates.json](candidates.json) until a maintainer accepts them in
     `config.yml` (they are then shown) or rejects them. See
     [CONFIGURATION.md](CONFIGURATION.md#mentions-review-the-full-text-mentions).
3. Results are merged into [citations_db.json](citations_db.json), the
   cumulative database. Duplicates are matched by DOI, arXiv id, HAL id or
   normalised title, then by first author, year (±1) and close titles, so that
   a preprint collapses into its published version. The published DOI, title,
   venue and year win; the arXiv and HAL ids stay as extra links. A work, once
   found, is kept even if a source stops returning it. Each entry records
   which references it cites (`cites`) and where it was found (`sources`).
4. Verification gate: before a DOI is shown, it is checked to be registered
   (doi.org handle API, any agency: Crossref, DataCite, ...), once per DOI. A
   DOI that does not exist is flagged (`doi_invalid`) and not shown.
5. The page is rendered from the database, grouped by year, directly from the
   metadata returned by the APIs (nothing is retyped).

The [Update Citations workflow](../../.github/workflows/update_citations.yml)
runs every Monday and commits the page, the database and the review queue
when they change. The mentions awaiting review are listed in the summary of
each run. It fails if no citation source can be reached.

Google Scholar is no longer queried: it blocks requests from GitHub runners.
The entries it found before are kept in the database (`"sources":
["google-scholar"]`).

## Usage

```bash
pip install -r scripts/citations/requirements.txt
python3 scripts/citations/generate_citations_page.py            # query APIs + render
python3 scripts/citations/generate_citations_page.py --offline  # render only
```

Optional environment variables (also read from repository secrets by the
workflow): `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`. Without them the
public rate limits apply, which is enough for a weekly run.

## Fixing the list

- **A missing paper**: add it under `manual:` in `config.yml`.
- **A wrong paper** (false positive, own reference…): add its DOI, arXiv id or
  title under `exclude:` in `config.yml`. Excluded works stay in the database
  but are not shown.
- **A wrong "Cites:" tag** (a source attributed the work to the wrong
  reference): add an entry under `overrides:` in `config.yml`, selecting the
  work by `doi`, `arxiv` or `title` and listing the reference keys in `cites`.
- **A new reference to track** (e.g. a new paper about the package): add it
  under `references:`.
