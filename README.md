# photon-index

[![validate](https://github.com/Lumina-hc/photon-index/actions/workflows/validate.yml/badge.svg)](https://github.com/Lumina-hc/photon-index/actions/workflows/validate.yml)
[![update-index](https://github.com/Lumina-hc/photon-index/actions/workflows/update.yml/badge.svg)](https://github.com/Lumina-hc/photon-index/actions/workflows/update.yml)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

The package registry for [LuminaLang](https://github.com/Lumina-hc/LuminaLang)'s
[`photon`](https://github.com/Lumina-hc/LuminaLang/blob/main/PACKAGES.md) package manager.

Browse it at **<https://lumina-hc.github.io/photon-index/>**.

Registered packages: `path` (paths), `json` (query, inspect and build JSON),
`semver` (version comparison and ranges), `template` ({key} templates),
`dotenv` (.env parser), `url` (percent-encoding and query strings), `uuid` (v4
UUIDs and short ids), and `sample_package` (registry smoke test).

The whole registry is this repository. No server, no database, no bill:
`index.json` and `packages/*.json` are plain static files, mirrored for free by
GitHub Pages, jsDelivr and raw.githubusercontent.com.

## Use it

```bash
pho search path      # search by name, tag or description
pho add path         # install the registered version by name
pho update           # force a refresh of the cached index
```

`pho` tries the mirrors in this order and moves to the next one on failure:

1. `https://lumina-hc.github.io/photon-index/index.json` — GitHub Pages, rebuilt on every push
2. `https://cdn.jsdelivr.net/gh/Lumina-hc/photon-index@main/index.json` — jsDelivr CDN, caches `@main` for up to 12 h
3. `https://raw.githubusercontent.com/Lumina-hc/photon-index/main/index.json` — authoritative, no CDN

The last good copy is cached in `~/.photon/index.json` (or `$PHOTON_HOME/index.json`),
so searching and installing by name keep working offline. Override the list with
`PHOTON_INDEX=url1,url2`; local file paths are accepted, which is how the client
is tested.

## Layout

| Path | Purpose |
| --- | --- |
| `index.html` | The browsable package list served as the Pages landing page |
| `index.json` | Generated aggregate index, the only file `pho` reads |
| `packages/<name>.json` | One entry per package, the source of truth |
| `schema.json` | JSON Schema for entries and the index |
| `scripts/scan.py` | Discovers GitHub repos tagged with the `luminalang-package` topic |
| `scripts/build_index.py` | Validates `packages/` and rebuilds `index.json` |
| `.github/workflows/update.yml` | Daily + manual scan, rebuild and commit |
| `.github/workflows/validate.yml` | Validates every pull request |

An entry looks like this:

```json
{
  "name": "path",
  "repo": "github:Lumina-hc/path",
  "ref": "v0.1.0",
  "version": "0.1.0",
  "description": "Path utilities for LuminaLang: normalize, join, split, basename, dirname, ext, stem.",
  "tags": ["path", "filesystem", "string", "utility"],
  "license": "Apache-2.0",
  "authors": ["Lumina-hc"],
  "commit": "d036a337d1094f9aaad4487072b9d55bf6c92734"
}
```

`ref` is the tag `pho` checks out; `commit` records what that tag pointed to when
the entry was written, purely for auditing. Consumers still resolve the ref
themselves and pin the result in `photon.lock`. `"pinned": true` protects an
entry from being overwritten by the scanner.

## Publish a package

1. Write `lumina.toml` at the root of a public GitHub repository:

   ```toml
   [package]
   name = "jsonkit"
   version = "1.2.0"
   description = "JSON parsing and emitting helpers"
   license = "Apache-2.0"
   authors = ["Someone"]
   tags = ["json", "encoding"]

   [lib]
   modules = ["jsonkit"]
   ```

2. Tag the release and push the tag:

   ```bash
   git tag v1.2.0
   git push origin v1.2.0
   ```

3. From the package repository, generate the entry:

   ```bash
   pho publish                 # writes .photon-publish/packages/jsonkit.json
   pho publish --pr            # or commit it here and open the PR for you (needs GITHUB_TOKEN)
   ```

4. Copy `.photon-publish/packages/<name>.json` into `packages/` of this
   repository and open a pull request, or let `--pr` do it. CI validates the file
   and rebuilds `index.json`; after merge, `pho search jsonkit` finds it.

Prefer automation? Add the `luminalang-package` topic to your repository: the
daily workflow reads `lumina.toml` from your default branch, records the latest
tag and writes the entry. Hand-written pull requests always work too and take
priority, which is what `pinned` is for.

## Build locally

```bash
python scripts/build_index.py            # rebuild index.json from packages/
python scripts/build_index.py --check    # exit 1 if index.json is stale
python scripts/scan.py                   # optional: needs GITHUB_TOKEN for the search API
```

Python 3.11+ is required (`tomllib`). `index.html` is a single static file with
no build step: it fetches `index.json` in the browser.

## Why static

A traditional registry needs a server, a database and an admin UI. For a small
language none of that pays off, and each piece is a single point of failure.
Static files on GitHub give the same result for nothing: free hosting behind a
global CDN, free CI for validation, and a reviewable history where adding a
package is a pull request instead of an opaque API call.

## License

Apache-2.0, same as LuminaLang. Package metadata belongs to its authors.
