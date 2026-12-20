"""Configuration model and loader for Vorg (~/.config/vorg.yaml)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import store

logger = logging.getLogger("organizer")

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "vorg.yaml"


@dataclass
class Config:
    """All resolved settings for one run. Paths are absolute ``Path`` objects."""
    source: Path
    process: Path
    movies: Path
    tv_shows: Path
    anime: Path
    unknown: Path
    duplicate: Path
    log_file: Path
    cache_file: Path
    runs_dir: Path
    # TMDB
    tmdb_key: str = ""
    tmdb_ttl: int = 30
    # Behavior
    ask_dup: bool = True
    upgrade_higher_quality: bool = True

    def library_root(self, media_type: str) -> Optional[Path]:
        return {
            "movie": self.movies,
            "tvshow": self.tv_shows,
            "anime": self.anime,
        }.get(media_type)

    def _rel_dest(self, base: Path, src: Path) -> Path:
        for root in (self.source, self.process):
            try:
                return base / src.relative_to(root)
            except ValueError:
                continue
        return base / src.name

    def unknown_dest(self, src: Path) -> Path:
        return self._rel_dest(self.unknown, src)

    def duplicate_dest(self, src: Path) -> Path:
        return self._rel_dest(self.duplicate, src)


def _first(section: dict, *keys: str, default: str, anchor: Optional[Path] = None) -> Path:
    val = default
    for k in keys:
        if section.get(k):
            val = str(section[k])
            break
    path = Path(val).expanduser()
    if anchor is not None and not path.is_absolute():
        path = anchor / path
    return path


def load_config(path: Path, source_override: Optional[Path] = None) -> Config:
    base = path.parent
    if not path.exists():
        logger.warning(f"Config not found: {path}")
    data = store.load_yaml(path, default=lambda: {}) or {}

    paths = data.get("paths", {}) or {}
    tmdb = data.get("tmdb", {}) or {}
    behavior = data.get("behavior", {}) or {}

    source = (
        Path(source_override).expanduser()
        if source_override
        else _first(paths, "source", "queue", default=str(base / "_Queue"))
    )
    process = (
        Path(str(paths["process"])).expanduser()
        if paths.get("process")
        else source.parent / "_Process"
    )

    return Config(
        source=source,
        process=process,
        movies=_first(paths, "movies", default=str(base / "Movie")),
        tv_shows=_first(paths, "tv_shows", default=str(base / "TV Show")),
        anime=_first(paths, "anime", default=str(base / "Anime")),
        unknown=_first(paths, "unknown", default=str(base / "_Unknown")),
        duplicate=(
            Path(str(paths["duplicate"])).expanduser()
            if paths.get("duplicate")
            else source.parent / "_Duplicate"
        ),
        log_file=_first(paths, "log_file", default="organize.log", anchor=base),
        cache_file=_first(paths, "cache_file", default="cache.json", anchor=base),
        runs_dir=_first(paths, "runs_dir", default="vorg-runs", anchor=base),
        tmdb_key=str(tmdb.get("api_key", "") or ""),
        tmdb_ttl=int(tmdb.get("cache_ttl_days", 30) or 30),
        ask_dup=bool(behavior.get("ask_on_duplicate", True)),
        upgrade_higher_quality=bool(behavior.get("upgrade_higher_quality", True)),
    )
