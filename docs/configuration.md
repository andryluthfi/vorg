# Configuration

All settings live in a YAML file at **`~/.config/vorg.yaml`**
(`%USERPROFILE%\.config\vorg.yaml` on Windows). Copy the template and edit it:

```bash
# Windows
copy config.example.yaml %USERPROFILE%\.config\vorg.yaml
# macOS / Linux
mkdir -p ~/.config && cp config.example.yaml ~/.config/vorg.yaml
```

Point the tool at a different file with `--config PATH`. The config holds your API
key and cookies, so keep it out of version control (`config.example.yaml` is the
shareable template).

## `paths:`

| Key | Meaning |
|-----|---------|
| `source` | Source folder that is scanned for files to organize. Override per-run with `--source PATH`. |
| `movies` | Destination root for movies. |
| `tv_shows` | Destination root for TV shows. |
| `anime` | Destination root for anime. |
| `jav` | Destination root for JAV. |
| `unknown` | Where unclassifiable / guard-rejected files go (kept OUT of the clean library). |
| `log_file` | Log file path (auto-generated). |
| `cache_file` | Metadata cache path (auto-generated). |

Paths may be absolute (`D:\Media\Movie`) or relative. Relative `log_file` /
`cache_file` resolve next to the config file (`~/.config`). `~` is expanded.

## `tmdb:`

| Key | Meaning |
|-----|---------|
| `api_key` | Free key from <https://www.themoviedb.org/settings/api>. Leave blank to skip TMDB (titles then come only from the filename). |
| `cache_ttl_days` | How long (days) to trust cached TMDB/AniList/JAVDB results before re-fetching. Default `30`. |

## `javdb:`

Optional — only needed to enrich JAV titles/actresses/covers. JAVDB sits behind
Cloudflare, so it needs cookies from a real browser session. Full walkthrough:
[javdb-cookies.md](javdb-cookies.md).

| Key | Meaning |
|-----|---------|
| `cf_clearance` | Cloudflare clearance cookie. **Expires ~30 min** — refresh before a JAV run. |
| `session_cookie` | The `_jdb_session` cookie from the same session. |
| `user_agent` | The exact `User-Agent` string of that browser session (must match). |

Leave all three blank to skip JAVDB; JAV files are then named by code only.

## `behavior:`

| Key | Meaning |
|-----|---------|
| `ask_on_duplicate` | `false` (recommended): silently skip a file if the destination already exists. `true`: prompt interactively. Interactive prompts are unsuitable for unattended/background runs. |

## `whisperjav:`

Optional — powers `vorg --jav-subtitles`. Generates subtitles for JAV library
videos that don't have them: [WhisperJAV](https://github.com/meizhong986/WhisperJAV)
transcribes the Japanese audio, then a local Ollama model translates it. Needs a
WhisperJAV install with the `[cli]` and `[translate]` extras, and Ollama running
locally with a model pulled.

| Key | Meaning |
|-----|---------|
| `bin` | Path to `whisperjav`/`whisperjav.exe` inside the WhisperJAV venv. |
| `translate_bin` | Path to `whisperjav-translate`/`.exe` in the same venv. |
| `mode` | WhisperJAV ASR pipeline: `fidelity`\|`balanced`\|`fast`\|`faster`\|`transformers`\|`qwen`. Default (and current best) is `qwen` — see below. **Never use `faster`.** |
| `qwen_generator` | `qwen3`\|`anime-whisper`. Only used when `mode: qwen`. Default `anime-whisper` — see below. |
| `sensitivity` | `conservative`\|`balanced`\|`aggressive`. Only affects `balanced`/`fidelity`/`fast` modes (no-op for `qwen`). `aggressive` catches quieter/whispered speech at the cost of a few more transcription artifacts. |
| `vad_threshold` | Only affects `balanced`/`fidelity`/`fast` modes (no-op for `qwen`, which has its own ASMR-tuned VAD). 0.0–1.0, lower = more sensitive. Default `0.08`. |
| `ollama_model` | The Ollama model tag used for translation. **Use an uncensored/abliterated model** (e.g. `huihui_ai/qwen3-abliterated:8b`) — a safety-tuned model will refuse or sanitize adult-content translation instead of doing it. |
| `target` | Output language: `english`\|`indonesian`\|`spanish`\|`chinese`\|`portuguese`\|`french`. |
| `tone` | `standard` (faithful translation — recommended) or `pornify` (deliberately embellishes the dialogue into generic Western-porn phrasing/clichés; not literal, don't use it if you want the Japanese-specific nuance preserved). |

**Never set `mode: faster`.** It's WhisperJAV's speed-optimized pipeline, but it
hardcodes empty scene-detection params and does not apply `sensitivity` or
`vad_threshold` at all — verified two ways: `--dump-params` shows its VAD config
staying empty regardless of the flags, and two live transcriptions with
different flag values produced byte-identical output. On a real 2-hour JAV
file it silently dropped ~86 minutes of dialogue, including the entire final
19 minutes — Whisper's own fixed no-speech gate treated quiet/whispered lines
and moans as silence and never transcribed them.

**`mode: qwen` + `qwen_generator: anime-whisper` is the current best choice** —
confirmed on the same real 2-hour file:
- Reaches the true end of the audio with fewer total silence gaps than
  `balanced` (56.6 vs 78.1 min), at about the same transcription time (~11 min
  vs ~9 min).
- Almost eliminates classic Whisper hallucinations. Two spots `balanced`
  hallucinated as fabricated content — a YouTube-style "subscribe/like/hit the
  bell" outro, and a fake "subtitles by Hatsune Miku" credits screen — both
  transcribed as real, coherent dialogue instead with `anime-whisper`.
- Correctly picked up an established character's name in a line `balanced`
  rendered as a single disconnected word, showing better cross-scene
  consistency.

It uses its own scene detection (semantic audio clustering) and an ASMR-tuned
VAD model (`TransWithAI/Whisper-Vad-EncDec-ASMR`) instead of the
`sensitivity`/`vad_threshold` system, so those two keys are no-ops when
`mode: qwen`. Needs the `[cli]`, `[translate]`, and `[whisperseg]` extras
installed (`pip install "whisperjav[whisperseg]"` if you see
`WhisperSeg requires transformers`).

If `qwen`/`anime-whisper` isn't available on your install, `balanced` is the
fallback: it does run proper VAD-based scene detection and honors
`vad_threshold` — on the same file it went from 231 to 735 subtitle lines and
reached the true end of the audio, at ~3x the transcription time of `faster`
(9 min vs 3 min per 2hr video on an RTX 2080).

Output lands next to the video using vorg's subtitle naming convention:
`{video}.ja.whisperjav.srt` (native transcript, kept even if translation later
fails) and `{video}.{lang}.srt` (e.g. `.en.srt` — the one the library actually
uses). Leave `bin` unset to disable the feature entirely.

**First-run note:** `balanced` mode's per-scene VAD refinement looks for a
version-tagged Silero VAD cache (`snakers4_silero-vad_v3.1`) that WhisperJAV
never actually creates — it only ever caches the untagged `_master` version. If
that tagged folder is missing, WhisperJAV re-downloads the whole repo from
GitHub **once per detected scene**, which can burn through GitHub's anonymous
rate limit in under a minute on a long video and silently produce a 0-subtitle
result. `subtitles.py`'s `ensure_silero_vad_cache_aliases()` fixes this
automatically (aliases the `_master` cache folder to `_v3.1`/`_v4.0` before each
transcription), so this should never surface — noted here in case it ever does
on a fresh machine before the first successful run populates the cache.
