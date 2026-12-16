# Citations page

Generates [docs/citations.md](../../docs/citations.md), served at
<https://control-toolbox.org/citations>: the list of works citing
OptimalControl.jl or OptimalControlProblems.jl.

API keys and all `config.yml` options are documented in
[CONFIGURATION.md](CONFIGURATION.md).

## How it works

1. [config.yml](config.yml) lists the references to track (the Zenodo software
   DOI and the JOSS paper DOI), plus manual additions and exclusions.
2. [generate_citations_page.py](generate_citations_page.py) asks two open APIs
   for the works citing each reference:
   - [OpenAlex](https://openalex.org) (`cites:` filter),
   - [Semantic Scholar](https://www.semanticscholar.org) (`/citations` endpoint).
3. Results are merged into [citations_db.json](citations_db.json), the
   cumulative database: duplicates are matched by DOI, arXiv id or title; a
   work, once found, is kept even if a source stops returning it. Each entry
   records which references it cites (`cites`) and where it was found
   (`sources`).
4. The page is rendered from the database, grouped by year.

The [Update Citations workflow](../../.github/workflows/update_citations.yml)
runs every Monday and commits the page and the database when they change. It
fails if no source can be reached.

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
