"""Filename detection and title parsing — pure functions over :mod:`patterns`.

Nothing here touches the network, the filesystem, or configuration, which makes
this the most heavily unit-tested part of the package. The public entry point is
:func:`detect_media`; the rest are helpers it composes.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from . import patterns as pat

# ISO 639-1 language code lookup (name/3-letter → 2-letter)
LANG_MAP: dict[str, str] = {
    'english': 'en', 'eng': 'en',
    'french': 'fr', 'fre': 'fr', 'fra': 'fr',
    'spanish': 'es', 'spa': 'es',
    'german': 'de', 'ger': 'de', 'deu': 'de',
    'portuguese': 'pt', 'por': 'pt',
    'italian': 'it', 'ita': 'it',
    'dutch': 'nl', 'nld': 'nl',
    'japanese': 'ja', 'jpn': 'ja',
    'korean': 'ko', 'kor': 'ko',
    'chinese': 'zh', 'chi': 'zh', 'zho': 'zh',
    'arabic': 'ar', 'ara': 'ar',
    'russian': 'ru', 'rus': 'ru',
    'hindi': 'hi', 'hin': 'hi',
    'turkish': 'tr', 'tur': 'tr',
    'polish': 'pl', 'pol': 'pl',
    'swedish': 'sv', 'swe': 'sv',
    'norwegian': 'no', 'nor': 'no',
    'danish': 'da', 'dan': 'da',
    'finnish': 'fi', 'fin': 'fi',
    'czech': 'cs', 'cze': 'cs',
    'hungarian': 'hu', 'hun': 'hu',
    'romanian': 'ro', 'ron': 'ro',
    'greek': 'el', 'gre': 'el',
    'hebrew': 'he', 'heb': 'he',
    'thai': 'th', 'tha': 'th',
    'vietnamese': 'vi', 'vie': 'vi',
    'indonesian': 'id', 'ind': 'id',
    'malay': 'ms', 'msa': 'ms',
}


# ── Title cleaning ──────────────────────────────────────────────────────────

def strip_prefix(name: str) -> str:
    prev = None
    cur = name.strip()
    while cur != prev:
        prev = cur
        for p in pat.PREFIX_PATTERNS:
            cur = re.sub(p, "", cur, flags=re.IGNORECASE).strip()
    return cur


def _titlecase_lowercase_release(s: str) -> str:
    """Capitalize each word's first letter, apostrophe-safe ("ocean's" stays
    "Ocean's", not "Ocean'S"). Only called on titles with zero uppercase letters
    anywhere — a strong signal the source is an all-lowercase scene release
    ("the.batman.2022...") rather than a deliberately-styled title, so this
    can't clobber real casing. TMDB/AniList enrichment overrides this fallback
    whenever the API is available; it only matters when it isn't."""
    return re.sub(r"(^|(?<=[\s\-]))([a-z])", lambda m: m.group(2).upper(), s)


def clean_title(raw: str, is_tv: bool = False) -> str:
    title = raw
    if is_tv:
        title = re.sub(r"\s*\(\d{4}\)\s*$", "", title)  # strip premiere year
    # Only replace dots/underscores with spaces when they're acting as filename
    # separators (no existing spaces in the string).
    already_spaced = " " in title
    for find, rep in pat.TITLE_CLEAN_RULES:
        if already_spaced and find == r"[._]":
            continue  # dots are content (e.g. "a.m.", "12.00"), not separators
        title = re.sub(find, rep, title, flags=re.IGNORECASE)
    title = title.strip()
    if title and title == title.lower() and re.search(r"[a-z]", title):
        title = _titlecase_lowercase_release(title)
    return title


def valid_show_title(title: str) -> bool:
    """Reject obviously-bad 'show titles' that leak through loose patterns:
    leech tags (contain '@'), bare domains, or naked JAV/product codes.
    A real show title has at least one alphabetic word of 2+ letters and is not
    just an UPPER-case studio code."""
    t = title.strip()
    if not t or "@" in t:
        return False
    # domain-like leftovers, e.g. "hhd800.com", "gg5.co"
    if re.search(r"\b[a-z0-9]+\.(?:com|net|org|to|tv|me|cc|xyz|co|io)\b", t, re.I):
        return False
    # naked JAV/product code as the whole title, e.g. "MIDV-067", "SSIS 698".
    # The digits are required: a letters-only all-caps token is a legitimate show
    # title ("FROM", "MASH", "DEVS"), and a real code without digits cannot exist —
    # detect_jav already claims those before detect_tv ever runs.
    if re.fullmatch(r"[A-Z]{2,7}[-_ ]?\d{1,5}", t):
        return False
    # must contain at least one alphanumeric run (not only symbols)
    if not re.search(r"[A-Za-z0-9]{2,}", t):
        return False
    return True


def is_anime_by_group(name: str) -> bool:
    """True if name has a bracket prefix matching a known anime release group."""
    m = re.match(r'^\[([^\]]{1,30})\]', name.strip())
    if not m:
        return False
    group = re.sub(r'[\s\-_]', '', m.group(1)).lower()
    for known in pat.ANIME_GROUPS:
        known_norm = re.sub(r'[\s\-_]', '', known).lower()
        if known_norm in group or group in known_norm:
            return True
    return False


def season_from_folder(folder_name: str) -> int:
    """Extract season number from a folder name like '(Season 01)' or 'S02'."""
    for p in pat.FOLDER_SEASON_PATTERNS:
        m = re.search(p, folder_name, re.IGNORECASE)
        if m and m.group("season"):
            return int(m.group("season"))
    return 0


# ── Per-type detection ──────────────────────────────────────────────────────


def detect_tv(name: str, folder_hint: str = "") -> Optional[dict]:
    """Try all TV patterns against name; use folder_hint for season fallback."""
    cleaned = strip_prefix(name)
    for p in pat.TV_PATTERNS:
        m = re.search(p["pattern"], cleaned, re.IGNORECASE)
        if not m:
            continue
        g = m.groupdict()
        raw_title = (g.get("title") or "").strip()
        title = clean_title(raw_title, is_tv=True) if raw_title else ""

        season = int(g["season"]) if g.get("season") else p.get("season_default", 1)
        episode = int(g["episode"]) if g.get("episode") else 0
        ep_end  = int(g["episode_end"]) if g.get("episode_end") else 0
        ep_title = clean_title(g.get("episode_title") or "", is_tv=False)

        # The loose "Title - NN" / episode-only patterns are only trustworthy in a
        # genuine anime context: an anime release group, or a parent folder that
        # actually names a season. Otherwise a stray "<code>-208" (e.g. a JAV
        # code) would masquerade as episode 208.
        folder_season = season_from_folder(folder_hint) if folder_hint else 0
        if p.get("episode_in_folder"):
            anime_ctx = is_anime_by_group(name) or (
                folder_hint and is_anime_by_group(folder_hint))
            if not folder_season and not anime_ctx:
                continue
            if folder_season:
                season = folder_season

        if not title or not valid_show_title(title):
            continue  # need a plausible show title

        return {
            "type": "tvshow", "title": title, "season": season,
            "episode": episode, "episode_end": ep_end, "episode_title": ep_title,
            "is_season_pack": p.get("is_season_pack", False),
            "pattern": p.get("name", ""),
        }
    return None


def detect_movie(name: str) -> Optional[dict]:
    from datetime import date
    max_year = date.today().year + 1   # allow next-year pre-releases, no more
    cleaned = strip_prefix(name)
    for p in pat.MOVIE_PATTERNS:
        m = re.search(p["pattern"], cleaned, re.IGNORECASE)
        if not m:
            continue
        g = m.groupdict()
        raw_title = (g.get("title") or "").strip()
        title = clean_title(raw_title, is_tv=False) if raw_title else ""
        year_s = g.get("year", "")
        year = int(year_s) if year_s and year_s.isdigit() else 0
        if year > max_year:
            # A "year" beyond next year is part of the title ("Blade Runner
            # 2049"), not a release year — this pattern misfired; try the next.
            continue
        if title and year:
            return {"type": "movie", "title": title, "year": year,
                    "pattern": p.get("name", "")}
    return None


def detect_media(name: str, folder_hint: str = "") -> Optional[dict]:
    """Classify a filename into movie / tvshow / anime, or None."""
    # 1. TV / Anime.
    result = detect_tv(name, folder_hint)
    if result:
        if is_anime_by_group(name) or (folder_hint and is_anime_by_group(folder_hint)):
            result["type"] = "anime"
        return result
    if folder_hint and folder_hint != name:
        result = detect_tv(folder_hint)
        if result:
            if is_anime_by_group(folder_hint):
                result["type"] = "anime"
            return result

    # 3. Movie.
    result = detect_movie(name)
    if result:
        return result
    if folder_hint and folder_hint != name:
        result = detect_movie(folder_hint)
        if result:
            return result

    return None


# ── Subtitle language ───────────────────────────────────────────────────────

def subtitle_lang(path: Path) -> str:
    """Extract a language code from a subtitle filename stem.

    movie.en.srt → 'en' | movie.forced.en.srt → 'forced.en' | movie.srt → ''
    """
    parts = path.name.split(".")
    if len(parts) >= 3:
        cand = parts[-2]
        if re.match(r"^[a-zA-Z]{2,3}$", cand):
            if len(parts) >= 4 and parts[-3].lower() == "forced":
                return f"forced.{cand.lower()}"
            return cand.lower()
    return ""


def lang_from_subtitle_name(stem: str) -> str:
    """Infer ISO 639-1 code from a subtitle filename stem.

    'English' → 'en' | 'Canadian.fre' → 'fr' | '1_English' → 'en' |
    '2_English' → 'en.2' (track > 1 gets a numeric suffix).
    """
    prefix_m = re.match(r'^(\d+)[_.]', stem)
    prefix = prefix_m.group(1) if prefix_m else ''
    clean = re.sub(r'^\d+[_.]', '', stem)
    for tok in reversed(re.split(r'[._\s]+', clean.lower())):
        if tok in LANG_MAP:
            lang = LANG_MAP[tok]
            return f"{lang}.{prefix}" if prefix and prefix != '1' else lang
    return ''


def titles_match(a: str, b: str) -> bool:
    """True if two title strings are similar enough to be the same work.

    Uses word-overlap ratio so transliterations like 'Shingeki no Kyojin' still
    match against themselves, while 'The Wire' won't match any anime.
    """
    def normalize(s: str) -> str:
        s = s.lower()
        s = re.sub(r"[^a-z0-9\s]", " ", s)
        s = re.sub(r"\s+", " ", s).strip()
        s = re.sub(r"^the\s+", "", s)
        return s

    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    wa, wb = set(na.split()), set(nb.split())
    overlap = len(wa & wb)
    shorter = min(len(wa), len(wb))
    if shorter <= 1:      # single-content-word titles must match exactly
        return False
    return overlap / shorter >= 0.6
