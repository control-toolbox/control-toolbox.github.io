# Configuring the citations page

This guide explains how to configure the generator of
<https://control-toolbox.org/citations>: the API keys used by the weekly
workflow, and the `config.yml` file. See [README.md](README.md) for how the
generator works.

## API keys

The generator queries two open APIs. Both work without a key, with shared
public limits:

- **OpenAlex**: without a key, all requests from the same IP address share
  one small daily budget. On GitHub runners this budget is shared with other
  users.
- **Semantic Scholar**: without a key, requests share a global rate limit
  and often get `429 Too Many Requests`. The script retries with a growing
  delay, but a run can still fail.

A key gives each API its own quota. Both keys are free.

| Secret name                | Used by          | Sent as                 |
|----------------------------|------------------|-------------------------|
| `OPENALEX_API_KEY`         | OpenAlex         | `api_key` URL parameter |
| `SEMANTIC_SCHOLAR_API_KEY` | Semantic Scholar | `x-api-key` header      |

### 1. Get the keys

**OpenAlex**: sign in at <https://openalex.org/settings/api> and copy the
key. The key is available right away.

**Semantic Scholar**: fill in the request form at
<https://www.semanticscholar.org/product/api#api-key-form>. The key arrives
by email, usually after a few days.

### 2. Store them as repository secrets

The workflow
[update_citations.yml](../../.github/workflows/update_citations.yml) already
reads both secrets. Nothing else needs to change.

With the GitHub CLI, from the repository folder (you are prompted for the
value, which is not shown or saved in your shell history):

```bash
gh secret set OPENALEX_API_KEY
gh secret set SEMANTIC_SCHOLAR_API_KEY
gh secret list    # check
```

Or in the browser: **Settings → Secrets and variables → Actions → New
repository secret**. You need admin rights on the repository.

A missing secret is passed as an empty value and the API is called without a
key, so you can add the two keys at different times.

### 3. Check

```bash
gh workflow run update_citations.yml
gh run watch
```

In the log of the *Generate citations page* step, each source should report
`N found` with no `⚠️` line. A run fails only when no source responds.

### Running locally

```bash
export OPENALEX_API_KEY=...            # optional
export SEMANTIC_SCHOLAR_API_KEY=...    # optional
python3 scripts/citations/generate_citations_page.py
```

Never commit a key to the repository.

## `config.yml`

[config.yml](config.yml) has seven sections. Works are matched by DOI, arXiv
id, HAL id or title. Title matching ignores case and punctuation.

### `references`: what is tracked

The works whose citations are collected. `key` is the internal name used in
`cites`, and `label` is the text of the "Cites:" tag on the page.

```yaml
references:
  - key: joss
    label: OptimalControl.jl (JOSS)
    doi: 10.21105/joss.10630
```

The page tracks the references of OptimalControl.jl (Zenodo software and JOSS
paper) and of OptimalControlProblems.jl (Zenodo software). Their citing works
are listed together, by year; the "Cites:" tags tell which reference each work
cites. To track another package, add its reference here and the package to
`packages` below.

The references are excluded from the list automatically. For example, the
JOSS paper cites the Zenodo software but is not shown as a citation.

Give the concept DOI of a Zenodo record (the DOI of all versions), not the
DOI of one version. A reference may list `aliases`, other DOIs of the same
work (an arXiv preprint, a HAL deposit with its own DOI), queried as well.

### `packages`: subtitle and "To cite" box

The packages named in the subtitle ("N works citing …") and in the "To cite"
box at the top of the page. The box links to the citing section of each
documentation, which gives the reference and its BibTeX entry: the page does
not copy them, so they cannot go out of date.

```yaml
packages:
  - name: OptimalControl.jl
    cite: https://control-toolbox.org/OptimalControl.jl/stable/#Citing-us
```

### `exclude`: remove a work

Removes a wrong match from the page, or rejects a full-text mention. The work stays in `citations_db.json`,
so it does not come back at the next run.

```yaml
exclude:
  dois: [10.1234/abcd]
  arxiv: ["2501.01234"]
  hal: [hal-01234567]
  titles: ["Some unrelated paper"]
```

### `mentions`: review the full-text mentions

Some works name a package without citing it formally (a URL in a footnote, a
sentence such as "solved with OptimalControl.jl"). The generator finds them
with the full-text search of OpenAlex and HAL, for the `terms` below, but does
not show them: they wait in [candidates.json](candidates.json). Each run lists
them in its log and in the summary of the workflow run, with where they were
found.

```yaml
mentions:
  terms:
    - text: OptimalControl.jl
      cites: software          # tag suggested for the works it finds
  accept:
    - hal: hal-05042176        # select by doi, arxiv, hal or title
    - doi: 10.1137/25m1746896
      cites: [software, joss]  # optional: default is the suggested tags
```

To review a candidate, open it and check that it uses or discusses the
package (not, for example, a talk of the developers, or an unrelated "control
toolbox"). Then:

- **accept** it: add it under `mentions.accept`. It moves to the database and
  is shown, with the "Cites:" tags of the terms that found it (or `cites`).
- **reject** it: add its id under `exclude`. It leaves the queue.

Then apply the change with `--offline` (below). Keep the terms specific: a
generic phrase such as "control toolbox" matches hundreds of unrelated works.
A candidate that a citation source later finds is moved to the database
without review.

### `overrides`: fix the "Cites:" tags

Sets which references a work is shown as citing, when a source attributes it
to the wrong one. Only the page is affected.

```yaml
overrides:
  - doi: 10.1109/ICRA55743.2025.11128790
    cites: [software]
```

The script prints a warning when an override matches no work or uses an
unknown key.

### `manual`: add a missing work

Adds a work that neither API finds, for example one seen on Google Scholar
or in a HAL repository. Only `title` is required.

```yaml
manual:
  - title: Some thesis using OptimalControl.jl
    authors: [Jane Doe]
    year: 2026
    venue: PhD thesis, Université X
    url: https://theses.hal.science/tel-01234567
    cites: [software]
```

Once added, the work is stored in `citations_db.json`. If an API finds it
later, the two records are merged.

### Applying a change

After editing `config.yml`, apply it to the database and the review queue and
re-render the page, without querying the APIs:

```bash
python3 scripts/citations/generate_citations_page.py --offline
```

Or run the workflow, which also fetches new citations.
