"""Walk the source folder and yield the media/subtitle files worth processing."""
from __future__ import annotations

import re
import logging
from pathlib import Path

from . import patterns as pat

logger = logging.getLogger("organizer")

# (file_path, file_hint, folder_hint)
ScanItem = tuple[Path, str, str]


def is_media(p: Path) -> bool:
    return p.suffix.lower() in pat.VIDEO_EXTENSIONS | pat.SUBTITLE_EXTENSIONS


def is_sample(p: Path) -> bool:
    return bool(re.search(r"(?:^|[\W_])(?:sample\d*|trailer\d*|featurette\d*|tutorial)(?:[\W_]|$)",
                          p.stem, re.IGNORECASE))


# Download-site cruft that ships alongside rips and is never worth keeping:
# ad text files, saved-webpage ads, internet-shortcut links, and the CJK
# "更多…/最新…" (more/latest downloads) ad files.
_AD_RE = re.compile(r"(?i)^(?:www\..+\.txt|rarbg\.txt)$|\.(?:mht|url)$")


def is_junk(p: Path) -> bool:
    """True for files safe to delete outright when sweeping the source empty."""
    n = p.name
    if _AD_RE.search(n):
        return True
    if n.startswith(("更多", "最新")):
        return True
    # bundled download tutorials (e.g. Tutorial_JP.mp4)
    if p.stem.lower().startswith("tutorial") and p.suffix.lower() in pat.VIDEO_EXTENSIONS:
        return True
    return False


def scan(root: Path) -> list[ScanItem]:
    """Return (file, file_hint, folder_hint) for every media file under ``root``."""
    if not root.exists():
        logger.error(f"Source not found: {root}")
        return []

    results: list[ScanItem] = []
    for item in sorted(root.iterdir()):
        if item.is_file():
            if is_media(item):
                results.append((item, item.stem, ""))
        elif item.is_dir():
            results.extend(_collect(item, item.name))
    return results


def _collect(folder: Path, folder_hint: str, depth: int = 0) -> list[ScanItem]:
    if depth > 4:
        return []
    results: list[ScanItem] = []
    for item in sorted(folder.iterdir()):
        if item.is_file():
            if not is_media(item):
                continue
            if is_sample(item):
                logger.info(f"Skipping sample: {item.name}")
                continue
            results.append((item, item.stem, folder_hint))
        elif item.is_dir():
            results.extend(_collect(item, item.name, depth + 1))
    return results
