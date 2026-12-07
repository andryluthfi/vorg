"""Remote metadata clients for Vorg (TMDB, AniList, Wikipedia — zero NSFW deps)."""
from __future__ import annotations

import logging
import re
from typing import Optional

from .store import MetadataCache

logger = logging.getLogger("organizer")

try:
    import requests as _requests
    REQUESTS_OK = True
except ImportError:
    REQUESTS_OK = False


class ApiClient:
    """Cached access to TMDB, AniList, and Wikipedia."""

    def __init__(self, cache: MetadataCache, *, tmdb_key: str = ""):
        self.cache = cache
        self.tmdb_key = tmdb_key
        self._session: Optional["_requests.Session"] = None

    def _sess(self, ua: str = "Vorg/2.0") -> "_requests.Session":
        if self._session is None:
            self._session = _requests.Session()
            self._session.headers["User-Agent"] = ua
        return self._session

    def get_json(self, url: str, **kw) -> Optional[dict]:
        if not REQUESTS_OK:
            return None
        try:
            r = self._sess().get(url, timeout=12, **kw)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            logger.debug(f"HTTP GET {url}: {e}")
            return None

    def post_json(self, url: str, **kw) -> Optional[dict]:
        if not REQUESTS_OK:
            return None
        try:
            r = self._sess().post(url, timeout=12, **kw)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            logger.debug(f"HTTP POST {url}: {e}")
            return None

    # ── TMDB ────────────────────────────────────────────────────────────────

    def tmdb_search_tv(self, title: str) -> Optional[dict]:
        key = f"tv::{title.lower()}"
        if self.cache.fresh(key):
            return self.cache.get(key)
        if not self.tmdb_key:
            return None
        data = self.get_json(
            "https://api.themoviedb.org/3/search/tv",
            params={"query": title, "api_key": self.tmdb_key},
        )
        results = (data or {}).get("results") or []
        result = results[0] if results else None
        self.cache.set(key, result)
        return result

    def tmdb_episode(self, show_id: int, season: int, episode: int) -> Optional[dict]:
        key = f"ep::{show_id}::{season}::{episode}"
        if self.cache.fresh(key):
            return self.cache.get(key)
        if not self.tmdb_key:
            return None
        data = self.get_json(
            f"https://api.themoviedb.org/3/tv/{show_id}/season/{season}/episode/{episode}",
            params={"api_key": self.tmdb_key},
        )
        self.cache.set(key, data)
        return data

    def tmdb_search_movie(self, title: str, year: int = 0) -> Optional[dict]:
        key = f"movie::{title.lower()}::{year}"
        if self.cache.fresh(key):
            return self.cache.get(key)
        if not self.tmdb_key:
            return None
        params: dict = {"query": title, "api_key": self.tmdb_key}
        if year:
            params["year"] = year
        data = self.get_json("https://api.themoviedb.org/3/search/movie", params=params)
        results = (data or {}).get("results") or []
        result = results[0] if results else None
        self.cache.set(key, result)
        return result

    # ── Wikipedia ───────────────────────────────────────────────────────────

    def wiki_search_tv(self, title: str) -> Optional[str]:
        key = f"wiki::{title.lower()}"
        if self.cache.fresh(key):
            return self.cache.get(key)
        data = self.get_json(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": f"{title} TV series",
                    "limit": 3, "format": "json"},
        )
        names = data[1] if (data and len(data) > 1) else []
        result = re.sub(r"\s*\(.*?\)", "", names[0]).strip() if names else None
        self.cache.set(key, result)
        return result

    # ── AniList ─────────────────────────────────────────────────────────────

    def anilist_search(self, title: str) -> Optional[dict]:
        key = f"anilist::{title.lower()}"
        if self.cache.fresh(key):
            return self.cache.get(key)
        query = (
            "query($s:String){Media(search:$s,type:ANIME,sort:SEARCH_MATCH)"
            "{id title{romaji english}format episodes}}"
        )
        data = self.post_json(
            "https://graphql.anilist.co",
            json={"query": query, "variables": {"s": title}},
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        media = (data or {}).get("data", {}).get("Media")
        result = None
        if media:
            t = media.get("title", {})
            result = {
                "id": media.get("id"),
                "title_romaji": t.get("romaji"),
                "title_english": t.get("english"),
                "format": media.get("format"),
                "episodes": media.get("episodes"),
            }
        self.cache.set(key, result)
        return result
