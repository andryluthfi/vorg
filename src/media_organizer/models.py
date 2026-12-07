"""Core data structures shared across Vorg (Movies, TV Shows, Anime)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class MediaFile:
    """A single file discovered in the source, plus everything we learn about it."""
    source: Path
    media_type: str = "unknown"   # "movie" | "tvshow" | "anime" | "unknown"
    hint: str = ""                # name string used for detection

    # TV show / anime
    show_title: str = ""
    official_show_title: str = ""
    show_id: int = 0
    season: int = 0
    episode: int = 0
    episode_end: int = 0          # second episode in a multi-ep file
    episode_title: str = ""
    is_season_pack: bool = False

    # Movie
    movie_title: str = ""
    official_movie_title: str = ""
    movie_id: int = 0
    year: int = 0

    # File metadata
    is_subtitle: bool = False
    lang_code: str = ""           # e.g. "en", "fr", "forced.en"

    # Computed destination
    dest: Optional[Path] = None
    skip_reason: str = ""         # non-empty → skip this file
