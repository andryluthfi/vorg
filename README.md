# Vorg

Clean, reliable media organizer for **Movies, TV Shows, and Anime** powered by TMDB, AniList, and Wikipedia.

> Looking for JAV organization? That now lives in its own dedicated repository: **`Vorg-NSFW`** (`vorg-nsfw`).

## Key Features
- **Strict naming standard & guard:** Nothing enters `Movie/`, `TV Show/`, or `Anime/` unless the computed path matches the exact layout standard.
- **Smart TV Show vs Anime disambiguation:** Uses TMDB `origin_country` (`JP`) + `Animation` genre before consulting AniList, so Western live-action shows are never misclassified as anime, while anime episodes still receive official episode titles.
- **Real-world filename parser:** Strips scene/leech prefixes, CJK/full-width torrent banners (`【...】`), and supports `SxxExx`, `Title - ENN`, `[SubsPlease] Title - NN (1080p)`, and multi-episode ranges.
- **Crash-safe & reversible:** Incremental cache flush every 10 lookups, copy-first staging (`_Process`), and per-run JSONL move journals with `vorg --undo latest`.

## Usage

```bash
pip install -e .

# 1. Preview without touching files
vorg --dry-run

# 2. Preview a specific folder
vorg --source "D:\Downloads\Movies" --dry-run

# 3. Run live
vorg

# 4. Undo the latest live run
vorg --undo latest
```
