# Architecture

## Modules

Each module has a single responsibility; `organizer.py` is a thin orchestrator
that wires them together.

| File | Responsibility |
|------|----------------|
| `models.py` | `MediaFile` dataclass — the object that flows through the pipeline. |
| `config.py` | `Config` dataclass + `load_config()` (YAML loader). |
| `store.py` | Data layer: JSON/YAML load/save, `file_hash()`, the content-hash cache (an unchanged file is parsed once), and `MetadataCache` (TTL API cache + decisions). |
| `clients.py` | `ApiClient` — all remote lookups (TMDB, AniList, Wikipedia, JAVDB, Google-translate, cover download), each cached. |
| `detect.py` | Pure filename detection & title parsing (`detect_media` and helpers). No I/O. |
| `naming.py` | `compute_dest`, the strict guard (`dest_matches_standard`, `guarded_dest`), `sanitize`. |
| `scanner.py` | Walk the source folder into `(file, file_hint, folder_hint)` items. |
| `enrich.py` | `Enricher` — detection dict → populated `MediaFile`, plus subtitle inference. |
| `mover.py` | Execute the planned moves; clean up empty dirs. |
| `staging.py` | Copy-first staging + run manifest (loader/writer via `store`). |
| `ui.py` | The shared `console`, run header, plan tables, interactive prompts. |
| `organizer.py` | `MediaOrganizer` orchestrator + `run()`; exposes thin facades for tests. |
| `cli.py` | `argparse` entry point. |
| `patterns.py` | Pure data: ordered regex tables. Edit to teach new filename styles. |
| `__main__.py` | Thin `python -m media_organizer` entry point. |
| `tests/test_organizer.py` | Regression tests (detection, dest formatting, strict guard). |

## Data model

`MediaFile` (a dataclass) carries one file through the pipeline: its source path,
detected `media_type` (`movie` / `tvshow` / `anime` / `jav` / `unknown`), parsed
title/season/episode or JAV code, enriched metadata, the computed `dest`, and a
`skip_reason` if it was diverted.

## Pipeline

```
scan queue
   │
   ▼
detect_media(name, folder_hint)          # order matters
   ├─ detect_jav      → JAV code (site prefixes like hhd800.com@ stripped first)
   ├─ detect_tv       → SxxExx / NxEE / season-pack patterns
   │      └─ _valid_show_title()          # reject '@', domains, ALL-CAPS codes
   │      └─ _is_anime_by_group()         # promote to 'anime' on known groups
   └─ detect_movie    → Title + (Year)
   │
   ▼
enrich  (skipped with --no-api)
   ├─ TV/Anime → TMDB episode titles, AniList match
   └─ JAV      → JAVDB scrape via curl_cffi → JP title + actress + cover,
                 then translated to natural English
   │
   ▼
_compute_dest()        # builds the standard path for the media type
   │
   ▼
_guarded_dest() ──►  _dest_matches_standard()   # STRICT GUARD
   │  pass                         │ fail
   ▼                               ▼
clean library (move)          _Unknown (skip_reason = "bad-format")
```

## Detection design notes

- **JAV before TV.** A raw code like `DLDSS-208` looks like `Title - Episode 208`
  to the loose TV patterns, so JAV is matched first — and site-mirror prefixes
  (`hhd800.com@`, `gg5.co@`) are stripped so the code surfaces.
- **Anime groups are conservative.** Only genuine fansub groups mark a file as anime.
  General release groups (PSA, RARBG-RG, YTS) were removed to stop live-action shows
  (e.g. *Dark*) being misfiled as anime.
- **Title validation.** `_valid_show_title()` rejects leech tags, bare domains, and
  ALL-CAPS product codes, while still allowing legitimate one-word (`Dark`, `Lost`)
  and numeric (`1899`, `24`) titles.

## Enrichment / networking

- HTTP for TMDB/AniList uses `requests`; JAVDB and Google-translate calls use
  `curl_cffi` with `impersonate="chrome"` to defeat Cloudflare's TLS fingerprinting.
- All lookups are cached in `cache_file` for `cache_ttl_days`; only *positive*
  results are trusted from cache so past failures are retried.

## Output guarantee

The strict guard (`docs/naming-standard.md`) is the invariant that keeps the library
clean: nothing enters `Movie/`, `TV Show/`, `Anime/`, or `JAV/` unless its full path
matches the exact standard for its type. Everything else lands in `_Unknown`.
