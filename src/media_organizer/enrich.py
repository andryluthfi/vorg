"""Turn raw detection dicts into enriched MediaFiles (Movies, TV Shows, Anime)."""
from __future__ import annotations

import logging
from collections import defaultdict

from . import detect, naming
from .clients import ApiClient
from .config import Config
from .models import MediaFile

logger = logging.getLogger("organizer")

_TMDB_ANIMATION_GENRE_ID = 16


def _tmdb_is_japanese_anime(tmdb: dict | None) -> bool:
    """True when TMDB explicitly tags the TV show as Japanese Animation."""
    if not tmdb:
        return False
    origins = tmdb.get("origin_country") or []
    genres = tmdb.get("genre_ids") or []
    return ("JP" in origins) and (_TMDB_ANIMATION_GENRE_ID in genres)


class Enricher:
    def __init__(self, cfg: Config, client: ApiClient):
        self.cfg = cfg
        self.client = client

    def enrich_tvshow(self, mf: MediaFile, no_api: bool) -> None:
        if no_api:
            mf.official_show_title = mf.show_title
            return

        tmdb = self.client.tmdb_search_tv(mf.show_title)
        tmdb_id = 0
        if tmdb:
            mf.official_show_title = tmdb.get("name") or mf.show_title
            tmdb_id = tmdb.get("id") or 0
            mf.show_id = tmdb_id
        else:
            wiki = self.client.wiki_search_tv(mf.show_title)
            mf.official_show_title = wiki or mf.show_title

        # Only promote TV Show -> Anime when TMDB confirms Japanese Animation
        # (prevents Western live-action shows from being hijacked by AniList),
        # or when TMDB had no match at all.
        if _tmdb_is_japanese_anime(tmdb) or tmdb is None:
            ani = self.client.anilist_search(mf.show_title)
            if ani and ani.get("format") not in (None, "MOVIE", "MUSIC"):
                romaji = ani.get("title_romaji") or ""
                english = ani.get("title_english") or ""
                if (
                    detect.titles_match(mf.show_title, romaji)
                    or detect.titles_match(mf.show_title, english)
                ):
                    mf.media_type = "anime"
                    mf.official_show_title = english or romaji or mf.official_show_title
                    mf.show_id = ani.get("id") or tmdb_id

        # Still fetch TMDB episode title even if promoted to Anime!
        if mf.episode and not mf.is_season_pack and tmdb_id:
            ep = self.client.tmdb_episode(tmdb_id, mf.season, mf.episode)
            if ep and ep.get("name"):
                mf.episode_title = ep["name"]

    def enrich_anime(self, mf: MediaFile, no_api: bool) -> None:
        if no_api:
            mf.official_show_title = mf.show_title
            return

        ani = self.client.anilist_search(mf.show_title)
        if ani:
            mf.official_show_title = (
                ani.get("title_english") or ani.get("title_romaji") or mf.show_title
            )
            mf.show_id = ani.get("id") or 0

        tmdb = self.client.tmdb_search_tv(mf.official_show_title or mf.show_title)
        if tmdb:
            if not ani:
                mf.official_show_title = tmdb.get("name") or mf.show_title
            tmdb_id = tmdb.get("id") or 0
            if mf.episode and not mf.is_season_pack and tmdb_id and mf.season > 0:
                ep = self.client.tmdb_episode(tmdb_id, mf.season, mf.episode)
                if ep and ep.get("name"):
                    mf.episode_title = ep["name"]

    def enrich_movie(self, mf: MediaFile, no_api: bool) -> None:
        if no_api:
            mf.official_movie_title = mf.movie_title
            return
        tmdb = self.client.tmdb_search_movie(mf.movie_title, mf.year)
        if tmdb:
            mf.official_movie_title = tmdb.get("title") or mf.movie_title
            mf.movie_id = tmdb.get("id") or 0
            if not mf.year:
                rd = tmdb.get("release_date", "")
                if rd:
                    mf.year = int(rd[:4])
        else:
            mf.official_movie_title = mf.movie_title

    def apply_detection(self, mf: MediaFile, det: dict, no_api: bool) -> None:
        dtype = det.get("type")

        if dtype in ("tvshow", "anime"):
            mf.media_type = dtype
            mf.show_title = det.get("title") or ""
            mf.season = det.get("season") or (1 if dtype == "tvshow" else 0)
            mf.episode = det.get("episode") or 0
            mf.episode_end = det.get("episode_end") or 0
            mf.episode_title = det.get("episode_title") or ""
            mf.is_season_pack = det.get("is_season_pack", False)
            (self.enrich_tvshow if dtype == "tvshow" else self.enrich_anime)(mf, no_api)
        elif dtype == "movie":
            mf.media_type = "movie"
            mf.movie_title = det.get("title") or ""
            mf.year = det.get("year") or 0
            self.enrich_movie(mf, no_api)

        mf.dest = naming.guarded_dest(self.cfg, mf)
        if mf.dest is None:
            mf.dest = self.cfg.unknown_dest(mf.source)
            mf.skip_reason = mf.skip_reason or "no-dest"

    def infer_subtitles(self, files: list[MediaFile]) -> int:
        folder_media: dict = defaultdict(list)
        for mf in files:
            if mf.media_type not in ("movie", "tvshow", "anime"):
                continue
            if mf.is_subtitle or mf.skip_reason:
                continue
            folder_media[mf.source.parent].append(mf)

        count = 0
        for mf in files:
            if not mf.is_subtitle or mf.media_type != "unknown":
                continue

            candidates: list[MediaFile] = []
            for folder in (mf.source.parent, mf.source.parent.parent):
                c = folder_media.get(folder, [])
                if c:
                    candidates = c
                    break
            if not candidates:
                continue

            types = {c.media_type for c in candidates}
            if len(types) != 1:
                continue
            mtype = types.pop()

            if mtype == "movie":
                keys = {(c.official_movie_title or c.movie_title, c.year) for c in candidates}
            else:
                keys = {
                    (c.official_show_title or c.show_title, c.season, c.episode)
                    for c in candidates
                }
            if len(keys) != 1:
                continue

            ref = candidates[0]
            mf.media_type = mtype
            if mtype == "movie":
                mf.movie_title, mf.official_movie_title = ref.movie_title, ref.official_movie_title
                mf.movie_id, mf.year = ref.movie_id, ref.year
            else:
                mf.show_title, mf.official_show_title = ref.show_title, ref.official_show_title
                mf.show_id, mf.season = ref.show_id, ref.season
                mf.episode, mf.episode_end = ref.episode, ref.episode_end
                mf.episode_title = ref.episode_title

            mf.lang_code = detect.lang_from_subtitle_name(mf.source.stem) or mf.lang_code
            mf.skip_reason = ""
            mf.dest = naming.guarded_dest(self.cfg, mf)
            if mf.dest is None:
                mf.dest = self.cfg.unknown_dest(mf.source)
                mf.skip_reason = mf.skip_reason or "no-dest"
            else:
                count += 1
        return count
