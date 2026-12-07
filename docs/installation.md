# Installation

## Requirements

- **Python 3.10 or newer** (`python --version`)
- Windows is the primary target (paths and the `.bat` launchers assume it), but the
  package itself is cross-platform.

## From source

```bash
git clone https://github.com/your-username/media-organizer.git
cd media-organizer
pip install -r requirements.txt
```

### Recommended: a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

### Editable install (exposes the `media-organizer` command)

```bash
pip install -e .
media-organizer --dry-run
```

Without an editable install, run the package by putting `src` on the path:

```bash
set PYTHONPATH=src           # Windows
python -m media_organizer --dry-run
```

## Dependencies

| Package     | Why |
|-------------|-----|
| `requests`  | TMDB / AniList HTTP calls |
| `rich`      | terminal tables, progress bars, panels |
| `curl_cffi` | impersonates a real Chrome TLS fingerprint to get past Cloudflare on JAVDB |

Dev/build extras live in `requirements-dev.txt` (`pytest`, `pyinstaller`).

## Building a standalone `.exe`

```bash
pip install -r requirements.txt -r requirements-dev.txt
python scripts/build_exe.py
```

The result is `dist/media-organizer.exe`. It reads `~/.config/vorg.yaml` by default
(copy `config.example.yaml` there first), or pass `--config PATH`. The `dist/` folder
is git-ignored except for `.gitkeep`.
