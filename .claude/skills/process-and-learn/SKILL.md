---
name: process-and-learn
description: Process a new drop in the vorg _Queue, then close the loop by learning from it. Run the organizer to produce output, manually audit the plan against ground truth, hand-fix the classification until the output is correct, then encode each correction as a code patch + regression test so the same case is handled automatically next time. Use when the user drops new files into _Queue and wants them organized AND wants the tool improved from what it got wrong.
---

# process-and-learn

A closed feedback loop for the `media_organizer` (vorg) app: **run → audit → fix
by hand → verify → patch the code → lock with a test**. The point is not just to
sort one drop, but to make the tool permanently better at the cases this drop
exposed.

Run every command from the repo root: `E:\Workspace\Code\Andry-Luthfi\Vorg`.
Detection/naming never need the network, so audit with `--no-api` (fast, and
JAVDB cookies are usually stale). Never do live moves during the audit — only
`--dry-run`.

## Step 1 — See what was dropped

```bash
find "G:/Drop/Video/_Queue" -mindepth 1 -type f | wc -l
cd "G:/Drop/Video/_Queue" && ls -1        # top-level items
find . -type f \( -iname '*.mp4' -o -iname '*.mkv' -o -iname '*.m4v' \
   -o -iname '*.avi' -o -iname '*.mov' -o -iname '*.ts' -o -iname '*.wmv' \) | sort
```

## Step 2 — Run the app to get output (dry-run, captured)

```bash
cd "E:/Workspace/Code/Andry-Luthfi/Vorg"
PYTHONPATH=src COLUMNS=200 python -m media_organizer \
    --config config.yaml --dry-run --no-api < /dev/null > /tmp/vorg_dryrun.txt 2>&1
tail -5 /tmp/vorg_dryrun.txt          # the summary bar (counts per category)
```

The plan has panels: MOVIES / TV SHOWS / ANIME / JAV / UNRECOGNIZED + a summary.

## Step 3 — Manually audit (this is the core)

Read the whole plan, especially **UNRECOGNIZED** and the **JAV** panel. For each
item decide the *correct* outcome yourself (ground truth), then bucket it:

- **Correctly handled** — leave it.
- **Correctly Unknown** — no code / no metadata source (e.g. western OnlyFans or
  SFM clips named by scene, hash-named files). This is the right output; do NOT
  force a match.
- **Real defect** — something with a real identity got the wrong destination, was
  dropped to _Unknown, or collided with another file.

Probe suspected defects directly instead of guessing:

```bash
PYTHONPATH=src python - <<'PY'
from pathlib import Path; import sys; sys.path.insert(0,"src")
from media_organizer import detect, naming, scanner
from media_organizer.config import load_config
from media_organizer.models import MediaFile
cfg = load_config(Path("config.yaml"))
def dest(n):
    d = detect.detect_media(n,"")
    if not d: return "UNDETECTED"
    mf=MediaFile(source=Path(n+".mp4")); mf.media_type=d["type"]
    mf.jav_code=d.get("code",""); mf.jav_part=d.get("part","")
    return naming.compute_dest(cfg, mf)
for n in ["OFJE-202-A","OFJE-202-B"]: print(n, "->", dest(n))   # collision check
print(scanner.is_sample(Path("Tutorial_JP.mp4")))                # junk check
PY
```

**Two collision/junk checks worth doing every time:**
- Multi-part releases (`-A/-B`, `-CD1/-CD2`, `-1/-2`) must resolve to *distinct*
  destinations, not the same filename.
- Site-bundled junk (`Tutorial_JP.mp4`, `sample`, `trailer`) must be filtered.

## Step 4 — Fix by hand until the output is right

For each real defect, edit the responsible module, then re-probe until the dest
is what you decided in Step 3. Where each concern lives:

| Symptom | Fix in |
|---------|--------|
| Wrong/missing classification, code parsing, part suffix | `src/media_organizer/detect.py` (+ `patterns.py` for new code formats) |
| Wrong destination path / collisions | `src/media_organizer/naming.py` |
| Junk/sample not skipped | `src/media_organizer/scanner.py` (`is_sample`) |
| New field carried code→dest | `models.py` + `enrich.py::apply_detection` |

Guard every new heuristic against false positives (e.g. a part matcher must NOT
eat `_UNCENSORED`, `-1080p`, `-4K`, a `-2020` year).

## Step 5 — Verify against the real drop

```bash
rm -rf src/media_organizer/__pycache__
PYTHONPATH=src COLUMNS=200 python -m media_organizer \
    --config config.yaml --dry-run --no-api < /dev/null > /tmp/vorg_dryrun2.txt 2>&1
grep -E "total\)" /tmp/vorg_dryrun2.txt | tail -1     # unknown count should drop
```

Confirm the specific items you targeted now appear where they should and the
correctly-Unknown items still stay Unknown.

## Step 6 — Lock it in with a regression test

Add cases to `tests/test_organizer.py` (see the `PARTS` / `JUNK` blocks for the
pattern: assert the fixed case AND a couple of near-miss false positives). Then:

```bash
python tests/test_organizer.py      # must print ALL N CASES PASSED
```

## Step 6b — Run it live and empty the queue

When the goal is to actually organize (not just audit), run live:

```bash
# Same volume (source and library on one drive) → direct move is instant.
# Copy-first staging would byte-copy the whole queue (e.g. 1.2 TB) — avoid it.
PYTHONPATH=src COLUMNS=200 python -m media_organizer \
    --config config.yaml --no-stage < /dev/null > /tmp/vorg_live.txt 2>&1
```

Run **with** API only if JAVDB cookies are fresh — probe one code first
(`ApiClient.javdb_search("SSIS-698")`); a 30-min-expiry `cf_clearance` means
enrich 209 JAVs before it lapses. Cache is warm after a dry-run, so a
dry-run-then-live sequence keeps the slow network out of the move.

**The queue must end empty.** The scan only moves video/subtitle files, so a live
run leaves behind loose images, PDFs, archives, and ad cruft. `mover.sweep_source`
handles this automatically now (deletes `scanner.is_junk`, relocates the rest to
`_Unknown/<session>/`), but verify:

```bash
find "G:/Drop/Video/_Queue" -type f | wc -l     # must be 0
```

If anything remains, that's a new leftover class — decide delete-vs-relocate,
encode it in `scanner.is_junk` (delete) or let the sweep relocate it, add a
`DELETE_JUNK` / `KEEP_ON_SWEEP` test case, and re-run.

## Step 7 — Summarise the learning

Report: what the drop contained, which defects the audit found, the exact code
patch + test for each, and confirmation that the correctly-Unknown items were
left alone. The patches are the durable output — next drop with the same shape
comes out right with no manual work.

## Known patterns already learned

- **Multi-part JAV** — `detect._jav_part()` captures `A–E` / `CD·/PART·/DISC·/VOL·`
  / bare 1–2 digits after the code; `naming.compute_dest` appends `-{part}` so
  parts share a folder but get unique filenames.
- **Bundled tutorial junk** — `scanner.is_sample()` also matches `tutorial`.
- **Genuinely unclassifiable** — western OF / SFM clips and hash-named files have
  no code and no metadata source; routing them to `_Unknown` is the *correct*
  output, not a bug to fix.
- **JAVDB IP-ban** — enriching a large batch (~200 codes) trips a 3–7 day IP ban
  (`403` "banned … 3-7日後解除"); the tail of the batch then falls back to
  code-only folder names. Mitigation in `clients.py`: jittered 2.5–4.5 s delay
  between JAVDB calls, and `ApiClient.javdb_blocked` — once a 403 ban is seen the
  run stops hitting JAVDB instead of digging the ban deeper. A ban is *not* a
  cookie problem; fresh cookies don't help, only a different IP or waiting.
- **Re-enrich later** — bare-code JAV folders left by a failed/blocked run are
  fixed with `python -m media_organizer --reenrich-jav`: it re-looks-up each
  `CODE`-named library folder and renames it (+ inner files, + cover) to
  `Actress - CODE - Title`. Run it once JAVDB access is back (ban lifted or new
  network — Cloudflare WARP worked). Code lives in `reenrich.py`.
- **TV episode digits** — patterns must accept `E\d{1,4}` (One Piece E1015,
  Bleach E100); with `\d{1,2}` the regex silently truncates E100 → E10 and the
  file is misfiled with no error. The strict guard likewise needs `E\d{2,4}`.
- **`S01 E01` split forms** — a separator between Sxx and Exx must be matched by
  a dedicated pattern placed BEFORE the season-pack patterns, or the bare-SXX
  pack pattern eats it and the episode number is dropped.
- **Movie year picking** — use a GREEDY title in the dot-year pattern so the
  LAST `year.` wins: `Blade.Runner.2049.2017.…` → title "Blade Runner 2049",
  year 2017. Reject date-based names (`Show.2024.01.15.…` lookahead) — those are
  talk-show episodes, not movies. Reject year > current+1 in `detect_movie` so a
  bare `Blade.Runner.2049` isn't a "2049 release". Bare `Title.Year` stems and
  `Title [Year]` are valid movie forms.
- **Romaji artifacts** — Google's romanizer splits kana ("Suzumura A Iri");
  `ApiClient._clean_romaji` glues ≤2-letter fragments into the given name, and
  `to_english_name` falls back to translate mode when romanization fails.
- **All-lowercase scene releases** — `the.batman.2022.2160p.web-dl` without a
  TMDB hit would keep a lowercase folder name. `detect.clean_title` now
  title-cases (apostrophe-safe) any extracted title that has zero uppercase
  letters anywhere — a reliable signal it's a lowercase release, not deliberate
  styling — so `--no-api` runs and TMDB misses still get a presentable name.
- **JAV subtitles** — `python -m media_organizer --jav-subtitles [--limit N]`
  wraps an external [WhisperJAV](https://github.com/meizhong986/WhisperJAV)
  install (`whisperjav:` in `vorg.yaml`) to transcribe Japanese audio and
  translate it via a local Ollama model — must be an uncensored/abliterated
  model, a safety-tuned one refuses adult content. Output:
  `{video}.ja.whisperjav.srt` (native, kept even on translate failure) and
  `{video}.{lang}.srt` (e.g. `.en.srt`, the one the library uses) — both land
  right next to the video with vorg's naming convention already satisfied, no
  extra rename needed. `subtitles.py` only drives the subprocess; it doesn't
  reimplement ASR/translation. `tone: standard` is faithful; `pornify`
  deliberately embellishes dialogue into generic Western-porn phrasing/clichés
  — if a translated subtitle "sounds like a Western actress" instead of
  matching Japanese-style dialogue, that's `pornify`; use `standard`.
- **`mode: faster` silently drops huge chunks of JAV audio — never use it.**
  Confirmed by direct investigation: `faster_pipeline.py` hardcodes
  `self.scene_detection_params = {}` ("Faster pipeline doesn't use scene
  detection") and never applies `--sensitivity`/`--vad-threshold` — two full
  transcriptions of the same 2hr file with different flag values came back
  byte-identical. It transcribes the "entire audio" in one Whisper pass with a
  fixed no-speech gate, so quiet/whispered lines and moans (extremely common in
  JAV) get silently treated as silence — on the test file this meant ~86 of 120
  minutes had zero dialogue, including the entire last 19 minutes. `mode:
  balanced` actually does VAD-based scene detection and honors `vad_threshold`:
  same file went 231 → 735 subtitle lines and reached the true end of the
  audio. ~3x slower (9 min vs 3 min per 2hr video) — worth it, but see below,
  `qwen`/`anime-whisper` beats even this.
- **Balanced mode's Silero VAD cache has a version-name mismatch** that can
  nuke a whole run: `faster` caches the VAD repo untagged
  (`snakers4_silero-vad_master`), but `balanced`'s per-scene refinement asks for
  a tagged version (`snakers4_silero-vad_v3.1`) and, finding no folder by that
  name, re-downloads the full repo from GitHub **once per detected scene**
  (hundreds of times on a long video) — exhausts GitHub's anonymous rate limit
  in well under a minute and the whole file comes back with 0 subtitles.
  Diagnosed via `--dump-params` + reading `silero.py`'s `_is_silero_vad_cached`.
  Fixed in `subtitles.py::ensure_silero_vad_cache_aliases()`, called before every
  transcription: aliases the `_master` cache dir to `_v3.1`/`_v4.0` names so the
  lookup always hits the local cache. If you ever see a run finish with
  "0 subtitles" and the log full of "Failed to load Silero VAD: HTTP Error
  403/429", this is why — check that the alias folders exist under
  `~/.cache/torch/hub/`.
- **`mode: qwen` + `qwen_generator: anime-whisper` beats `balanced` outright —
  now the default.** `anime-whisper` (litagin/anime-whisper) is a Whisper
  fine-tune for anime/VN dialogue; `mode: qwen` runs it through its own
  pipeline (semantic scene-clustering + an ASMR-tuned VAD,
  `TransWithAI/Whisper-Vad-EncDec-ASMR`, instead of the sensitivity/vad_threshold
  system — those two config keys are no-ops for this mode, see
  `subtitles.py::_transcribe_cmd`). On the same real 2hr test file vs
  `balanced`: fewer total silence gaps (56.6 vs 78.1 min) at about the same
  transcription time (~11 min vs ~9 min), AND it nearly eliminated classic
  Whisper hallucinations — a "subscribe/like/hit the bell" YouTube-outro
  hallucination and a fake "subtitles by Hatsune Miku" credits screen both
  became real, coherent dialogue instead, and it correctly picked up an
  established character's name ("Kazuya") where `balanced` produced a
  disconnected single word. Needs the `[whisperseg]` extra installed
  (`pip install "whisperjav[whisperseg]"`) — without it you'll see
  `WhisperSeg requires transformers` and the run fails immediately. If
  unavailable, fall back to `mode: balanced`, not `faster`.
