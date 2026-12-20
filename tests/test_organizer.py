"""Regression test suite for Vorg (Movies, TV Shows, Anime)."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from media_organizer import detect, naming
from media_organizer.config import Config
from media_organizer.enrich import Enricher
from media_organizer.journal import MoveJournal, undo_session
from media_organizer.models import MediaFile
from media_organizer.store import MetadataCache


def _cfg(tmp_path: Path) -> Config:
    return Config(
        source=tmp_path / "_Queue",
        process=tmp_path / "_Process",
        movies=tmp_path / "Movie",
        tv_shows=tmp_path / "TV Show",
        anime=tmp_path / "Anime",
        unknown=tmp_path / "_Unknown",
        duplicate=tmp_path / "_Duplicate",
        log_file=tmp_path / "organize.log",
        cache_file=tmp_path / "cache.json",
        runs_dir=tmp_path / "runs",
    )


@pytest.mark.parametrize(
    "name,folder,expected_type,expected_title",
    [
        ("Avatar (2009) [2160p] [4K] [BluRay]", "", "movie", "Avatar"),
        ("Blade.Runner.2049.2017.2160p.WEB-DL", "", "movie", "Blade Runner 2049"),
        (
            "【高清影视之家发布 www.HDBTHD.com】牢笼鬼魂[无字片源].Ghost.in.the.Cell.2026.2160p.NF.WEB-DL",
            "",
            "movie",
            "Ghost in the Cell",
        ),
        ("The.Bear.S03E01.Premiere.1080p.WEB-DL", "", "tvshow", "The Bear"),
        ("30.Rock.S01E01.1080p.WEBRip.x265-KONTRAST", "", "tvshow", "30 Rock"),
        ("[SubsPlease] Frieren - 01 (1080p)", "", "anime", "Frieren"),
        ("Prison School - E10 Uncensored v2 [1080p][x264]", "Prison School", "tvshow", "Prison School"),
        ("[Netaro] Attack on Titan - S01E02 [BD 1080p]", "", "anime", "Attack on Titan"),
    ],
)
def test_detection(name: str, folder: str, expected_type: str, expected_title: str):
    det = detect.detect_media(name, folder)
    assert det is not None
    assert det["type"] == expected_type
    assert det["title"].lower() == expected_title.lower()


def test_anime_drops_unknown_episode_title(tmp_path: Path):
    cfg = _cfg(tmp_path)
    mf = MediaFile(
        source=tmp_path / "_Queue" / "[SubsPlease] Frieren - 01.mkv",
        media_type="anime",
        official_show_title="Frieren",
        season=1,
        episode=1,
        episode_title="Unknown",
    )
    dest = naming.guarded_dest(cfg, mf)
    assert dest == cfg.anime / "Frieren" / "Season 1" / "Frieren - S01E01.mkv"


def test_western_tv_not_hijacked_by_anilist(tmp_path: Path):
    cfg = _cfg(tmp_path)
    client = MagicMock()
    client.tmdb_search_tv.return_value = {
        "id": 999,
        "name": "Dark",
        "origin_country": ["DE"],
        "genre_ids": [18, 9648],
    }
    client.tmdb_episode.return_value = {"name": "Secrets"}
    client.anilist_search.return_value = {
        "id": 123,
        "title_english": "Dark",
        "title_romaji": "Dark",
        "format": "TV",
    }
    enricher = Enricher(cfg, client)
    mf = MediaFile(source=tmp_path / "_Queue" / "Dark.S01E01.mkv")
    enricher.apply_detection(mf, {"type": "tvshow", "title": "Dark", "season": 1, "episode": 1}, no_api=False)
    assert mf.media_type == "tvshow"
    assert mf.dest == cfg.tv_shows / "Dark" / "Season 1" / "Dark - S01E01 - Secrets.mkv"
    client.anilist_search.assert_not_called()


def test_japanese_animation_promoted_to_anime_with_episode_title(tmp_path: Path):
    cfg = _cfg(tmp_path)
    client = MagicMock()
    client.tmdb_search_tv.return_value = {
        "id": 1429,
        "name": "Attack on Titan",
        "origin_country": ["JP"],
        "genre_ids": [16, 10759],
    }
    client.anilist_search.return_value = {
        "id": 16498,
        "title_english": "Attack on Titan",
        "title_romaji": "Shingeki no Kyojin",
        "format": "TV",
    }
    client.tmdb_episode.return_value = {"name": "To You, 2,000 Years in the Future"}
    enricher = Enricher(cfg, client)
    mf = MediaFile(source=tmp_path / "_Queue" / "Attack.on.Titan.S01E01.mkv")
    enricher.apply_detection(mf, {"type": "tvshow", "title": "Attack on Titan", "season": 1, "episode": 1}, no_api=False)
    assert mf.media_type == "anime"
    assert mf.dest == cfg.anime / "Attack on Titan" / "Season 1" / "Attack on Titan - S01E01 - To You, 2,000 Years in the Future.mkv"


def test_strict_guard(tmp_path: Path):
    cfg = _cfg(tmp_path)
    assert naming.dest_matches_standard(cfg, "movie", cfg.movies / "Avatar (2009)" / "Avatar (2009).mkv")
    assert not naming.dest_matches_standard(cfg, "movie", cfg.movies / "Avatar" / "Avatar.mkv")
    assert naming.dest_matches_standard(cfg, "tvshow", cfg.tv_shows / "Dark" / "Season 1" / "Dark - S01E01.mkv")
    assert not naming.dest_matches_standard(cfg, "tvshow", cfg.tv_shows / "Dark" / "Dark - S01E01.mkv")


def test_incremental_cache_and_journal_undo(tmp_path: Path):
    cache_path = tmp_path / "cache.json"
    cache = MetadataCache(cache_path, ttl_days=30, auto_flush_every=2)
    cache.set("k1", {"a": 1})
    assert not cache_path.exists()
    cache.set("k2", {"a": 2})
    assert cache_path.exists()

    src_dir = tmp_path / "src"
    dst_dir = tmp_path / "dst" / "Avatar (2009)"
    src_dir.mkdir(parents=True)
    dst_dir.mkdir(parents=True)
    src = src_dir / "Avatar.2009.mkv"
    dst = dst_dir / "Avatar (2009).mkv"
    dst.write_bytes(b"movie-data")

    j = MoveJournal(tmp_path / "runs", "2026-12-06-test")
    j.record(src, dst)
    reverted, errors = undo_session(tmp_path / "runs", "latest")
    assert reverted == 1 and errors == 0
    assert src.exists() and not dst.exists()


def test_mover_prefers_largest_quality_on_collision(tmp_path: Path):
    from media_organizer import mover
    cfg = _cfg(tmp_path)
    cfg.ask_dup = False
    cfg.source.mkdir(parents=True)
    small = cfg.source / "Black.Adam.2022.1080p.mkv"
    large = cfg.source / "Black.Adam.2022.2160p.mkv"
    small.write_bytes(b"x" * 100)
    large.write_bytes(b"y" * 500)

    dest = cfg.movies / "Black Adam (2022)" / "Black Adam (2022).mkv"
    files = [
        MediaFile(source=small, media_type="movie", dest=dest),
        MediaFile(source=large, media_type="movie", dest=dest),
    ]
    err = mover.execute(cfg, MagicMock(), files, dry_run=False)
    assert err == 0
    assert dest.exists() and dest.stat().st_size == 500
    assert (cfg.duplicate / "Black.Adam.2022.1080p.mkv").exists()


def test_mover_handles_readonly_source_files(tmp_path: Path):
    import os, stat
    from media_organizer import mover
    cfg = _cfg(tmp_path)
    cfg.source.mkdir(parents=True)
    ro = cfg.source / "ReadOnly.2020.mkv"
    ro.write_bytes(b"readonly-movie")
    os.chmod(ro, stat.S_IREAD)
    dest = cfg.movies / "ReadOnly (2020)" / "ReadOnly (2020).mkv"
    err = mover.execute(cfg, MagicMock(), [MediaFile(source=ro, media_type="movie", dest=dest)], dry_run=False)
    assert err == 0
    assert dest.exists() and not ro.exists()


def test_mover_upgrades_existing_library_file_with_higher_quality(tmp_path: Path):
    from media_organizer import mover
    cfg = _cfg(tmp_path)
    cfg.ask_dup = False
    cfg.upgrade_higher_quality = True
    cfg.source.mkdir(parents=True)
    dest = cfg.movies / "Pirates (2003)" / "Pirates (2003).mkv"
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"a" * 200)

    hi_res = cfg.source / "Pirates.2003.2160p.REMUX.mkv"
    hi_res.write_bytes(b"b" * 1000)

    err = mover.execute(cfg, MagicMock(), [MediaFile(source=hi_res, media_type="movie", dest=dest)], dry_run=False)
    assert err == 0
    assert dest.exists() and dest.stat().st_size == 1000
    assert (cfg.duplicate / "replaced-lower-quality" / "Pirates (2003).mkv").exists()
