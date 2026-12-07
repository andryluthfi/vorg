"""Destination paths and strict naming guard for Movies, TV Shows, and Anime."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

from .config import Config
from .models import MediaFile

logger = logging.getLogger("organizer")


def sanitize(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name


def compute_dest(cfg: Config, mf: MediaFile) -> Optional[Path]:
    ext = mf.source.suffix.lower()

    if mf.media_type == "tvshow":
        show = sanitize(mf.official_show_title or mf.show_title)
        if not show:
            return None
        season_dir = cfg.tv_shows / show / f"Season {mf.season}"
        if mf.is_season_pack and not mf.episode:
            return None

        ep1, ep2 = mf.episode, mf.episode_end
        ep_str = (
            f"S{mf.season:02d}E{ep1:02d}"
            if not ep2
            else f"S{mf.season:02d}E{ep1:02d}-E{ep2:02d}"
        )
        has_title = mf.episode_title and mf.episode_title.strip().lower() != "unknown"
        title_part = f" - {mf.episode_title}" if has_title else ""
        base = sanitize(f"{show} - {ep_str}{title_part}")
        lang = f".{mf.lang_code}" if (mf.is_subtitle and mf.lang_code) else ""
        return season_dir / f"{base}{lang}{ext}"

    if mf.media_type == "anime":
        show = sanitize(mf.official_show_title or mf.show_title)
        if not show:
            return None
        anime_root = cfg.anime / show
        if mf.is_season_pack and not mf.episode:
            return None

        ep1, ep2 = mf.episode, mf.episode_end
        ep_str = f"E{ep1:02d}" if not ep2 else f"E{ep1:02d}-E{ep2:02d}"
        # Drop placeholder "Unknown" episode titles just like TV Shows
        has_title = mf.episode_title and mf.episode_title.strip().lower() != "unknown"
        title_part = f" - {mf.episode_title}" if has_title else ""
        lang = f".{mf.lang_code}" if (mf.is_subtitle and mf.lang_code) else ""

        if mf.season > 0:
            base = sanitize(f"{show} - S{mf.season:02d}{ep_str}{title_part}")
            return anime_root / f"Season {mf.season}" / f"{base}{lang}{ext}"
        base = sanitize(f"{show} - {ep_str}{title_part}")
        return anime_root / f"{base}{lang}{ext}"

    if mf.media_type == "movie":
        title = sanitize(mf.official_movie_title or mf.movie_title)
        if not title:
            return None
        year_s = f" ({mf.year})" if mf.year else ""
        folder_name = sanitize(f"{title}{year_s}")
        lang = f".{mf.lang_code}" if (mf.is_subtitle and mf.lang_code) else ""
        return cfg.movies / folder_name / f"{folder_name}{lang}{ext}"

    return None


def dest_matches_standard(cfg: Config, mtype: str, dest: Path) -> bool:
    root = cfg.library_root(mtype)
    if root is None:
        return False
    try:
        parts = dest.relative_to(root).parts
    except ValueError:
        return False
    fname = parts[-1]
    esc = re.escape
    if mtype == "movie":
        return (
            len(parts) == 2
            and re.fullmatch(r".+ \(\d{4}\)", parts[0]) is not None
            and fname.startswith(parts[0])
        )
    if mtype == "tvshow":
        return (
            len(parts) == 3
            and re.fullmatch(r"Season \d+", parts[1]) is not None
            and re.match(esc(parts[0]) + r" - S\d{2}E\d{2,4}\b", fname) is not None
        )
    if mtype == "anime":
        if len(parts) == 3:
            return (
                re.fullmatch(r"Season \d+", parts[1]) is not None
                and re.match(esc(parts[0]) + r" - S\d{2}E\d{2,4}\b", fname) is not None
            )
        if len(parts) == 2:
            return re.match(esc(parts[0]) + r" - E\d{2,4}\b", fname) is not None
        return False
    return False


def guarded_dest(cfg: Config, mf: MediaFile) -> Optional[Path]:
    dest = compute_dest(cfg, mf)
    if dest is None:
        return None
    if dest.suffix == "":
        return dest
    if dest_matches_standard(cfg, mf.media_type, dest):
        return dest
    logger.warning(f"STRICT GUARD blocked (bad format/location): {mf.source.name} -> {dest}")
    mf.skip_reason = "bad-format"
    return None
