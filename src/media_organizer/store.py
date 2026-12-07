"""Data persistence layer: hash-cached JSON/YAML + incremental TTL MetadataCache."""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("organizer")


def file_hash(path: Path) -> str:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return ""


_CACHE: dict[str, tuple[str, Any]] = {}


def _load_cached(path: Path, parser: Callable[[str], Any], default: Any) -> Any:
    if not path.exists():
        return default() if callable(default) else default
    key = str(path.resolve())
    digest = file_hash(path)
    hit = _CACHE.get(key)
    if hit and hit[0] == digest:
        return hit[1]
    try:
        data = parser(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning(f"store: failed to parse {path}: {e}")
        return default() if callable(default) else default
    _CACHE[key] = (digest, data)
    return data


def load_json(path: Path, default: Any = None) -> Any:
    return _load_cached(path, json.loads, default)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    _CACHE[str(path.resolve())] = (file_hash(path), data)


def _yaml():
    try:
        import yaml
        return yaml
    except ImportError:
        raise ImportError("PyYAML is required. Install it with: pip install pyyaml")


def load_yaml(path: Path, default: Any = None) -> Any:
    yaml = _yaml()
    return _load_cached(path, lambda t: yaml.safe_load(t) or {}, default)


def save_yaml(path: Path, data: Any) -> None:
    yaml = _yaml()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")
    _CACHE[str(path.resolve())] = (file_hash(path), data)


class MetadataCache:
    """Persistent TTL cache with incremental auto-flush."""

    def __init__(self, path: Path, ttl_days: int = 30, auto_flush_every: int = 10):
        self.path = path
        self.ttl = timedelta(days=ttl_days)
        self.auto_flush_every = auto_flush_every
        self._dirty_writes = 0
        raw = load_json(path, default=lambda: {}) or {}
        self.tmdb: dict = raw.get("tmdb", {})
        self.decisions: dict = raw.get("decisions", {})

    def fresh(self, key: str) -> bool:
        entry = self.tmdb.get(key)
        if not entry:
            return False
        ts = datetime.fromisoformat(entry.get("ts", "2000-01-01"))
        return datetime.now() - ts < self.ttl

    def get(self, key: str) -> Any:
        return self.tmdb.get(key, {}).get("data")

    def set(self, key: str, data: Any) -> None:
        self.tmdb[key] = {"data": data, "ts": datetime.now().isoformat()}
        self._dirty_writes += 1
        if self.auto_flush_every > 0 and self._dirty_writes >= self.auto_flush_every:
            self.save()

    def save(self) -> None:
        if not self.tmdb and not self.decisions and not self.path.exists():
            return
        save_json(self.path, {"decisions": self.decisions, "tmdb": self.tmdb})
        self._dirty_writes = 0
