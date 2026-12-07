# Usage

## Command

```bash
python -m media_organizer [OPTIONS]
```

(or `media-organizer` after `pip install -e .`, or the `.exe` from a build).

## Options

| Flag | Description |
|------|-------------|
| `--dry-run` | Show the full plan (what would move where) **without moving anything**. Always run this first. |
| `--no-api` | Skip all TMDB / AniList / JAVDB lookups. Titles fall back to what was parsed from the filename. Useful offline or when you just want fast structural sorting. |
| `--unknown-only` | List only the files that could **not** be classified. Implies `--dry-run`. |
| `--config PATH` | Path to the YAML config (default: `~/.config/vorg.yaml`). |
| `--source PATH` | Folder to tidy up — overrides `paths.source` in the config for this run. |
| `--no-stage` | Move directly from source instead of copy-first staging via `_Process`. Faster when source and library share a drive; skip when you want the crash-safety of staging. |
| `--reenrich-jav` | Re-lookup JAV library folders still named by bare code (JAVDB lookup failed earlier, e.g. an IP ban) and rename them to `Actress - CODE - Title` + fetch the cover. Run after JAVDB access is restored. |
| `--jav-subtitles` | Generate JAV subtitles for library videos that don't have them yet: WhisperJAV transcribes the Japanese audio, then a local Ollama model translates it. Needs `whisperjav:` configured — see [configuration.md](configuration.md). |
| `--limit N` | With `--jav-subtitles`: process at most N videos this run (each video is a slow transcribe+translate pass — useful to test before committing to the whole library). |
| `--verbose`, `-v` | Print debug detail to the console. |

## Typical workflow

```bash
# 1. Preview — nothing is touched
python -m media_organizer --dry-run

# 2. Inspect what it could not classify
python -m media_organizer --unknown-only

# 3. Once the plan looks right, run for real
python -m media_organizer

# Organize a different folder without editing the config
python -m media_organizer --source "D:\Some\Other\Folder" --dry-run
```

## Windows launchers

- `scripts/run_organize.bat` — dry-run, installs deps if missing.
- `scripts/run_organize_live.bat` — live mode (asks for confirmation first).

Both `cd` to the project root and set `PYTHONPATH=src` for you.

## What happens on a run

1. The **source** folder (from `vorg.yaml`, or `--source`) is scanned recursively.
2. Each media file is **classified** and **enriched** with metadata.
3. A destination path is computed and passed through the **strict guard**
   (see [naming-standard.md](naming-standard.md)). Anything that fails the guard is
   routed to `_Unknown` instead of the clean library.
4. In live mode the **copy-first staging** flow runs (see below); sample/junk files
   are skipped; a cover image is downloaded next to each JAV video.
5. Every action is written to the log file configured under `paths.log_file`.

## Copy-first staging (safety)

Live runs never move files straight out of the source. Instead:

1. **Snapshot & claim** — the top-level source items that the plan touches are
   recorded in a temp manifest (`%TEMP%\vorg_run_<id>.json`). Anything that lands
   in the source *after* this snapshot is **not** claimed, so a file/folder that
   arrives mid-run is never processed or deleted.
2. **Copy to `_Process`** — each claimed item is **copied** (not moved) into the
   `_Process` folder (`paths.process`, default `<source parent>\_Process`). The
   source is still fully intact at this point.
3. **Organize** — files are moved from `_Process` into the clean library.
4. **Finalize** — only if the run finished with **zero errors** are the claimed
   originals deleted from the source and the `_Process` copies cleaned up. If any
   error occurred, the source is left untouched and the manifest + `_Process`
   copies are kept for inspection/retry.

Pass `--no-stage` to skip staging and move directly from the source (faster, no
extra disk space, but not crash-safe).

## Notes on safety

- Existing destination files are **skipped** (never overwritten) when
  `ask_on_duplicate = false`.
- Results from TMDB/AniList/JAVDB are cached (`cache_file`) for `cache_ttl_days`
  to avoid hammering the APIs.
