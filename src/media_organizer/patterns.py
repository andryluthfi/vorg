"""
patterns.py  —  Media Organizer Pattern Definitions
====================================================
Edit this file to add new naming patterns as you encounter them.
The main program (organize.py) imports this module at startup.

HOW TO ADD A PATTERN
--------------------
1. Identify the format of the filename you want to handle.
2. Write a regex with NAMED groups (see required groups below).
3. Add a dict entry to TV_PATTERNS or MOVIE_PATTERNS.
4. Put MORE SPECIFIC patterns BEFORE more general ones.
5. Test with: python organize.py --dry-run

REQUIRED NAMED GROUPS
  TV Shows : title (optional), season, episode
             Optional extras: episode_end, episode_title
             Flags: season_default (int), is_season_pack (bool)
  Movies   : title, year (both required for auto-detection)

QUICK REGEX TIPS
  (?P<name>...)   named capture group
  [._\s]+         dot, underscore, or space separator (very common in filenames)
  (?:...)         non-capturing group
  (?i)            case-insensitive (already set in code via re.IGNORECASE)
"""

# ── FILE EXTENSION WHITELISTS ──────────────────────────────────────────────────
VIDEO_EXTENSIONS = {
    '.mkv', '.mp4', '.avi', '.mov', '.m4v', '.ts', '.wmv', '.flv', '.webm',
    '.m2ts', '.vob', '.ogv', '.3gp', '.mpeg', '.mpg', '.divx', '.xvid', '.rmvb',
}

SUBTITLE_EXTENSIONS = {
    '.srt', '.ass', '.ssa', '.vtt', '.sub', '.idx', '.smi', '.sup',
    '.sbv', '.dfxp', '.ttml', '.stl', '.pgs',
}

# ── PREFIX PATTERNS ────────────────────────────────────────────────────────────
# Stripped from the START of a filename before any further parsing.
# Order matters — applied top to bottom.
PREFIX_PATTERNS = [
    # Full-width CJK site banners + optional CJK title/tag before English title:
    # e.g. "【高清影视之家发布 www.HDBTHD.com】牢笼鬼魂[无字片源].Ghost.in.the.Cell.2026..."
    r'^【[^】]{1,120}】\s*(?:[\u4e00-\u9fff\u3000-\u303f\s]+(?:\[[^\]]{1,30}\])?[._\s]*)?',
    # www.UIndex.org    -    Title...   or   www.Torrenting.com   -   Title...
    r'^www\.\S+\s*-+\s*',
    # Mirror/leech site tags glued with '@':  hhd800.com@Title  /  gg5.co@Title
    r'^[A-Za-z0-9][A-Za-z0-9\-]*[.\s](?:com|net|org|to|tv|me|cc|xyz|co|app|info|biz|io)@\s*',
    # Bare "something@" still glued to the front as a leech tag
    r'^[A-Za-z0-9][A-Za-z0-9.\s\-]{0,20}@\s*',
    # [Anime Time] Title...   or   [HorribleRips] Title...   or   [naiyas] Title...
    r'^\[[^\]]{1,30}\]\s*',
]

# ── JUNK TOKEN PATTERN ─────────────────────────────────────────────────────────
# Alternation used to mark "end of useful info" in filenames.
# When the organizer sees one of these tokens it stops extracting the episode title.
QUALITY_ANCHOR = (
    r'(?=\b(?:2160|1080|720|480)[pP]\b'
    r'|\b(?:UHD|4K|SD)\b'
    r'|\b(?:BluRay|BDRip|BRRip|BD)\b'
    r'|\b(?:WEB-?DL|WEBRip|WEB)\b'
    r'|\b(?:HDTV|DVDRip|HDTS?|TELESYNC|CAM)\b'
    r'|\b(?:HULU|NF|AMZN|DSNP|HMAX|ATVP|PCOK|PMTP)\b'
    r'|\b(?:x264|x265|H\.?264|H\.?265|HEVC|AVC|AV1|VP9|XviD|DivX)\b'
    r'|\b(?:AAC|AC3|DDP?[\d.]*|DTS(?:-HD)?(?:MA)?|Atmos|TrueHD|FLAC|EAC3)\b'
    r'|\b(?:HDR10\+?|SDR|DV|DoVi|HLG|Dolby\.?Vision)\b'
    r'|\b(?:REMUX|REPACK|PROPER|REAL|UNRATED|EXTENDED)\b'
    r'|\b(?:Dual[._\s-]?Audio|Multi[._\s-]?Sub|ESubs?)\b'
    r'|\b(?:GER|ENG|JPN|ITA|FRE|FRA|SPA|RUS|KOR|MULTi?)[._\s-](?:GER|ENG|JPN|ITA|FRE|FRA|SPA|RUS|KOR|SUB)\b'
    r'|\b\d+(?:\.\d+)?(?:GB|MB)\b'
    r'|\[(?:rartv|TGx|EZTVx?\.to|YTS(?:\.MX)?)\])'
)

# Tokens to strip when cleaning a title (list of raw regex strings)
JUNK_TOKENS = [
    r'\b(?:2160|1080|720|480)[pP]\b',
    r'\bUHD\b', r'\b4K\b',
    r'\bBluRay\b', r'\bBDRip\b', r'\bBRRip\b',
    r'\bWEB-?DL\b', r'\bWEBRip\b', r'\bWEB\b',
    r'\bHDTV\b', r'\bDVDRip\b', r'\bHDTS?\b', r'\bTELESYNC\b', r'\bCAM\b',
    r'\bHULU\b', r'\bNF\b', r'\bAMZN\b', r'\bDSNP\b', r'\bHMAX\b',
    r'\bATV[Pp]\b', r'\bPCOK\b',
    r'\bx26[45]\b', r'\bH\.?26[45]\b', r'\bHEVC\b', r'\bAVC\b', r'\bAV1\b',
    r'\bXviD\b', r'\bDivX\b',
    r'\bAAC[\d.]*\b', r'\bAC3\b', r'\bDDP?[\d.]*\b', r'\bDTS(?:-HD)?(?:MA)?\b',
    r'\bAtmos\b', r'\bTrueHD\b', r'\bFLAC\b', r'\bEAC3\b', r'\bMP3\b',
    r'\bHDR10\+?\b', r'\bSDR\b', r'\bDV\b', r'\bDoVi\b', r'\bHLG\b',
    r'\b10[Bb]it\b', r'\b8[Bb]it\b',
    r'\bREMUX\b', r'\bREPACK\b', r'\bPROPER\b', r'\bREAL\b',
    r'\bUNRATED\b', r'\bEXTENDED\b', r'\bDIRECTORS?\.?CUT\b', r'\bCOMPLETE\b',
    r'\bDual[._\s-]?Audio\b', r'\bMulti[._\s-]?Sub\b', r'\bESubs?\b',
    # Language pair tags: GER-ENG, ENG-JPN, MULTi-SUB, etc.
    r'\b(?:GER|ENG|JPN|ITA|FRE|FRA|SPA|RUS|KOR|MULTi?)[._\s-](?:GER|ENG|JPN|ITA|FRE|FRA|SPA|RUS|KOR|SUB)\b',
    r'\d+(?:\.\d+)?(?:GB|MB)',
    r'\[(?:rartv|TGx|EZTVx?\.to|YTS(?:\.MX)?|TEMP)\]',
    # Stray leftover opening bracket/brace and surrounding space at the end
    r'\s*[\[\({]\s*$',
    # Release group at very end: -GROUPNAME  (all-caps or mixed)
    r'-[A-Z][A-Z0-9]{2,}$',
    # Hash in brackets: [7EE9F736]
    r'\[[0-9A-Fa-f]{6,}\]',
    # Bracket-wrapped site tags at end
    r'\[\w[\w.]+\]\s*$',
]

# ── ANIME RELEASE GROUPS ───────────────────────────────────────────────────────
# Bracket prefixes that strongly indicate an anime release.
# Used as a fast-path detector before AniList API lookup.
# Add more groups here as you encounter them in your library.
ANIME_GROUPS = {
    'horriblesubs', 'subsplease', 'erairaws', 'eraisubs',
    'animetime', 'animerg', 'ember', 'netaro', 'noobsubs',
    'commie', 'judas', 'nii-sama', 'akihitosubs',
    'naiyas', 'ohys-raws', 'ohysraws', 'smorzando',
    # NOTE: 'psa', 'rg', 'yts' removed — they are general-purpose release
    # groups (PSA/RARBG-RG/YTS), not anime-only, and caused live-action
    # shows like Dark (…HEVC-PSA) to be misclassified as anime.
}

# ── TV SHOW PATTERNS ───────────────────────────────────────────────────────────
# Tried IN ORDER — first match wins.
# Put more SPECIFIC patterns before more GENERAL ones.
#
# REQUIRED keys  : pattern
# OPTIONAL keys  : name, example, season_default, is_season_pack, episode_in_folder

TV_PATTERNS = [
    # ── SxxExx + episode title, spaces (UIndex style) ─────────────────────────
    # e.g. "Alien Earth S01E04 Observation 2160p ..."
    # e.g. "Gen V S02E01 New Year New U 2160p ..."
    # e.g. "Peacemaker 2022 S02E01 The Ties That Grind 2160p ..."
    {
        "name": "SxxExx + episode title (space-separated, UIndex)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,4})"
            r"(?:-?[Ee](?P<episode_end>\d{1,4}))?"
            r"\s+(?P<episode_title>(?!\d{3,4}[pP]\b)[A-Za-z].+?)"
            + QUALITY_ANCHOR
        ),
        "example": "Gen V S02E01 New Year New U 2160p AMZN WEB-DL",
    },
    # ── SxxExx (dots separator, episode title in dots after Exx) ─────────────
    # e.g. "1899.S01E01.The.Ship.1080p.NF.WEB-DL..."
    # e.g. "The.Bear.S03E01.Premiere.1080p..."
    # e.g. "Z.Nation.S05E07.Doc's.Stoned.History.1080p..."  (apostrophe allowed)
    {
        "name": "SxxExx + episode title (dot-separated)",
        "pattern": (
            r"(?P<title>(?:[A-Za-z0-9][A-Za-z0-9']*\.)+?)"
            r"[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,4})"
            r"(?:-?[Ee](?P<episode_end>\d{1,4}))?"
            r"\.(?P<episode_title>(?!\d{3,4}[pP]\b)[A-Za-z].+?)"
            + QUALITY_ANCHOR
        ),
        "example": "1899.S01E01.The.Ship.1080p.NF.WEB-DL",
    },
    # ── [Group] Title - S01E01 [quality][hash] ────────────────────────────────
    # e.g. "[Netaro] Attack on Titan - S01E01 [BD 1080p Ma10] [hash].mkv"
    # e.g. "[naiyas] Shingeki no Kyojin - S04E21[80] - (WEBDL 1080p ...)"
    {
        "name": "Anime: Title - SxxExx [quality]",
        "pattern": (
            r"(?P<title>.+?)\s*[-–]\s*"
            r"[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,4})"
            r"(?:\[\d+\])?"  # optional [absolute_ep]
        ),
        "example": "[Netaro] Attack on Titan - S01E02 [BD 1080p]",
    },
    # ── Standard SxxExx (dots, no episode title) ─────────────────────────────
    # e.g. "The.Bear.S03E01.1080p.WEB.mkv"
    # e.g. "alien.earth.s01e01.1080p.web.h264-successfulcrab.mkv"
    {
        "name": "SxxExx standard (dot-separated)",
        "pattern": (
            r"(?P<title>(?:[A-Za-z0-9']+[._])+?)"
            r"[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,4})"
            r"(?:-?[Ee](?P<episode_end>\d{1,4}))?"
        ),
        "example": "The.Bear.S03E01.1080p.WEB.mkv",
    },
    # ── Standard SxxExx (space-separated, no episode title) ──────────────────
    # e.g. "A Murder at the End of the World S01E01 1080p WEB"
    {
        "name": "SxxExx standard (space-separated)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"[Ss](?P<season>\d{1,2})[Ee](?P<episode>\d{1,4})"
            r"(?:-?[Ee](?P<episode_end>\d{1,4}))?"
        ),
        "example": "A Murder at the End of the World S01E01 1080p WEB",
    },
    # ── SxxExx with a separator between Sxx and Exx ───────────────────────────
    # e.g. "Show Name S01 E01 1080p WEB"  /  "Show.Name.S01.E01.1080p"
    # Must come BEFORE the season-pack patterns: without this, "S01 E01" matches
    # the bare-SXX pack pattern and the episode number is silently dropped.
    {
        "name": "SxxExx split (separator between Sxx and Exx)",
        "pattern": (
            r"(?P<title>.+?)[._\s]+"
            r"[Ss](?P<season>\d{1,2})[._\s]+[Ee](?P<episode>\d{1,4})"
            r"(?:-?[Ee](?P<episode_end>\d{1,4}))?"
        ),
        "example": "Show Name S01 E01 1080p WEB",
    },
    # ── Title - NxEExEE - Episode Title (multi-episode, x separator) ─────────
    # e.g. "The Office US - 4x01x02 - Fun Run.mkv"
    # e.g. "The Office US - 4x18x19 - Goodbye, Toby.mkv"
    # NOTE: must come BEFORE single-episode NxEE patterns
    {
        "name": "NxEExEE multi-episode (dash-separated)",
        "pattern": (
            r"(?P<title>.+?)\s*-\s*"
            r"(?P<season>\d{1,2})x(?P<episode>\d{2})x(?P<episode_end>\d{2})"
            r"(?:\s*(?:-\s*)?(?P<episode_title>[A-Za-z].+?))?\s*$"
        ),
        "example": "The Office US - 4x01x02 - Fun Run",
    },
    # ── Title - NxEE - Episode Title (Adventure Time / The Boys style) ───────
    # e.g. "Adventure Time - 1x01 - Slumber Party Panic.mp4"
    # e.g. "The Boys - 1x01 The Name of the Game.mkv"  (space, no dash before title)
    # e.g. "The Office - 2x02 Sexual Harassment.mkv"
    {
        "name": "NxEE with episode title (dash-separated)",
        "pattern": (
            r"(?P<title>.+?)\s*-\s*"
            r"(?P<season>\d{1,2})x(?P<episode>\d{2})"
            r"(?:\s*(?:-\s*)?(?P<episode_title>[A-Za-z].+?))?\s*$"
        ),
        "example": "The Boys - 1x01 The Name of the Game",
    },
    # ── Title NxEE - Episode Title (We Bare Bears style) ────────────────────
    # e.g. "We Bare Bears 3x01 - Grizzly The Movie.avi"
    # e.g. "We Bare Bears 3x08 - Charlie's Big Foot.avi"
    # NOTE: must come AFTER dash-separated so "Title - NxEE" is caught first
    {
        "name": "NxEE with episode title (space before ep, no dash)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"(?P<season>\d{1,2})x(?P<episode>\d{2})"
            r"(?:\s*-\s*(?P<episode_title>.+?))?\s*$"
        ),
        "example": "We Bare Bears 3x01 - Grizzly The Movie",
    },
    # ── Anime: Title SN - NN (season number embedded in show name) ───────────
    # e.g. "[HorribleRips] Attack on Titan S3 - 01 [1080p].mkv"
    {
        "name": "Anime: Title SN - NN (season embedded in name)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"[Ss](?P<season>\d{1,2})"
            r"\s*[-–]\s*"
            r"(?P<episode>\d{2,3})"
            r"(?:\s*\[|\s*$)"
        ),
        "example": "[HorribleRips] Attack on Titan S3 - 01 [1080p]",
    },
    # ── Anime: Title SN NN (space-separated season and episode) ──────────────
    # e.g. "[NoobSubs] Shingeki no Kyojin S3 38 (1080p Blu-ray 8bit AAC).mp4"
    {
        "name": "Anime: Title SN NN (space-separated, no dash)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"[Ss](?P<season>\d{1,2})\s+"
            r"(?P<episode>\d{2,3})"
            r"(?:\s*[\[(]|\s*$)"
        ),
        "example": "[NoobSubs] Shingeki no Kyojin S3 38 (1080p Blu-ray 8bit AAC).mp4",
    },
    # ── Anime / Series: Title - E01 ... (explicit E prefix, no season) ────────
    # e.g. "Prison School - E10 Uncensored v2 [1080p][x264]"
    {
        "name": "Anime/TV: Title - ENN",
        "pattern": (
            r"(?P<title>.+?)\s*[-–]\s*"
            r"[Ee](?P<episode>\d{2,4})"
            r"(?:-?[Ee](?P<episode_end>\d{2,4}))?"
            r"(?=\s|[\[(._]|$)"
        ),
        "season_default": 1,
        "example": "Prison School - E10 Uncensored v2 [1080p]",
    },
    # ── Anime: Title - NN (episode only, no season) ───────────────────────────
    # e.g. "[Anime Time] Attack On Titan - 01.mkv" (season from parent folder)
    # e.g. "[Anime Time] Shingeki no Kyojin The Final Season Part 2 - 01 [1080p]"
    # NOTE: episode_in_folder=True means season comes from parent folder name
    {
        "name": "Anime: Title - NN (episode only)",
        "pattern": (
            r"(?P<title>.+?)\s*[-–]\s*"
            r"(?P<episode>\d{2,3})"
            r"(?:\s*[\[(]|\s*$)"
        ),
        "season_default": 1,
        "episode_in_folder": True,
        "example": "[Anime Time] Attack On Titan - 01.mkv",
    },
    # ── Season pack: Title S01-S03 (multi-season) ────────────────────────────
    # e.g. "American.Gods.S01-S03.1080p.BluRay"
    # e.g. "Z Nation S01-S05 BluRay 10Bit 1080p"
    {
        "name": "Multi-season pack (SXX-SXX)",
        "pattern": r"(?P<title>.+?)[._\s]+[Ss](?P<season>\d{1,2})-[Ss]\d{1,2}",
        "is_season_pack": True,
        "example": "American.Gods.S01-S03.1080p.BluRay",
    },
    # ── Season pack: Title Season N COMPLETE ─────────────────────────────────
    # e.g. "American.Primeval.Season.1.COMPLETE.720p.NF.WEB-DL"
    # e.g. "Earth.Abides.Season.1.COMPLETE.1080p.AMZN.WEB-DL"
    {
        "name": "Season pack: Season N COMPLETE",
        "pattern": (
            r"(?P<title>.+?)[._\s]+"
            r"[Ss]eason[._\s]+(?P<season>\d{1,2})[._\s]+"
            r"(?:COMPLETE|S\d{2})"
        ),
        "is_season_pack": True,
        "example": "American.Primeval.Season.1.COMPLETE.720p",
    },
    # ── Season pack: Title SXX only (no episode) ─────────────────────────────
    # e.g. "1899.S01.1080p.NF.WEBRip..." (when NOT followed by Exx)
    # e.g. "1923 (2022) Season 1 S01 (1080p BluRay...)"
    {
        "name": "Season pack: SXX only (no episode)",
        "pattern": (
            r"(?P<title>.+?)[._\s]+"
            r"(?:[Ss]eason[._\s]+\d{1,2}[._\s]+)?"  # optional "Season N"
            r"[Ss](?P<season>\d{2})(?![Ee]\d)"       # Sxx NOT followed by Exx
            r"(?:[._\s]|$)"
        ),
        "is_season_pack": True,
        "example": "1899.S01.1080p.NF.WEBRip",
    },
    # ── Complete series pack ─────────────────────────────────────────────────
    # e.g. "Attack.On.Titan.Complete.Series.(S01-S04+OVA).1080p..."
    {
        "name": "Complete series pack",
        "pattern": (
            r"(?P<title>.+?)[._\s]+"
            r"(?:Complete[._\s]+Series|Complete[._\s]+Pack)"
        ),
        "is_season_pack": True,
        "season": 0,   # all seasons
        "example": "Attack.On.Titan.Complete.Series.(S01-S04+OVA).1080p",
    },
    # ── Season from folder name: "(Season NN)" or "Season NN" ────────────────
    # Used when the file itself has no season info but parent folder does.
    # e.g. parent="[Anime Time] Attack on titan (Season 01)", file="Attack On Titan - 01.mkv"
    # This pattern matches FOLDER NAMES, not file names.
    # Handled separately in scanner — listed here for reference only.
    # {
    #     "name": "Folder: (Season NN)",
    #     "pattern": r"\(?[Ss]eason\s*(?P<season>\d{1,2})\)?",
    #     "folder_only": True,
    # },
]

# ── MOVIE PATTERNS ─────────────────────────────────────────────────────────────
# Tried IN ORDER — first match wins.
# BOTH 'title' and 'year' must be present for a confident movie match.

MOVIE_PATTERNS = [
    # ── Title (Year) [quality tags] ───────────────────────────────────────────
    # e.g. "300 (2006) [2160p] [4K] [BluRay] [5.1] [YTS.MX]"
    # e.g. "Glass (2019) [2160p] [4K] [BluRay]"
    {
        "name": "Title (Year) [quality]",
        "pattern": r"(?P<title>.+?)\s*\((?P<year>(?:19|20)\d{2})\)",
        "example": "300 (2006) [2160p] [4K] [BluRay]",
    },
    # ── Title.Year.Quality (dot-separated) ───────────────────────────────────
    # e.g. "28.Years.Later.2025.1080p.AMZN.WEB-DL"
    # e.g. "Blade.Runner.2049.2017.2160p.WEB-DL"   (year-like number in title)
    # GREEDY title so the LAST year-followed-by-dot wins — a year-like number in
    # the title ("2049") must stay in the title, not become the release year.
    # The lookahead rejects date-based episodes ("The.Daily.Show.2024.01.15...")
    # which are TV, not movies.
    {
        "name": "Title.Year.Quality (dot-separated)",
        "pattern": (
            r"(?P<title>(?:[A-Za-z0-9']+\.)+)"
            r"(?P<year>(?:19|20)\d{2})\."
            r"(?!\d{1,2}\.\d{1,2}(?:\.|$))"
        ),
        "example": "28.Years.Later.2025.1080p.AMZN.WEB-DL",
    },
    # ── Title Year Quality (space/mixed) ─────────────────────────────────────
    # e.g. "300 Rise Of An Empire 2014 4K UHD WEBRip"
    # e.g. "A Quiet Place 2018 2160p UHD BluRay"
    # e.g. "www.UIndex.org - Final Destination Bloodlines 2025 1080p HC HDTS"
    {
        "name": "Title Year Quality (space-separated)",
        "pattern": (
            r"(?P<title>.+?)\s+"
            r"(?P<year>(?:19|20)\d{2})\s+"
            r"(?:2160|1080|720|480|4K|UHD|BluRay|WEB|HDTV|BRRip|HC|HDTS)"
        ),
        "example": "300 Rise Of An Empire 2014 4K UHD WEBRip",
    },
    # ── Title - (Year) - quality (dash-separated) ────────────────────────────
    # e.g. "Ayla - The Daughter of War (2017) - 720p - WEBRip - x264"
    {
        "name": "Title - (Year) dash-separated",
        "pattern": r"(?P<title>.+?)\s*\((?P<year>(?:19|20)\d{2})\)\s*-",
        "example": "Ayla - The Daughter of War (2017) - 720p - WEBRip",
    },
    # ── Title [Year] (bracketed year) ────────────────────────────────────────
    # e.g. "Movie Title [2020] 1080p WEBRip"
    {
        "name": "Title [Year] bracketed",
        "pattern": r"(?P<title>.+?)\s*\[(?P<year>(?:19|20)\d{2})\]",
        "example": "Movie Title [2020] 1080p WEBRip",
    },
    # ── Bare Title.Year at end of stem (no quality tags) ─────────────────────
    # e.g. "Oppenheimer.2023"   /   "Inception 2010"
    # LAST resort: only when the stem ENDS with the year. detect_movie rejects
    # future years, so a title that merely ends in a year-like number
    # ("Blade.Runner.2049") is not misread as a 2049 release.
    {
        "name": "Bare Title.Year (end of stem)",
        "pattern": (
            r"(?P<title>(?:[A-Za-z0-9']+[._\s])+?)"
            r"(?P<year>(?:19|20)\d{2})\s*$"
        ),
        "example": "Oppenheimer.2023",
    },
]

# ── FOLDER → SEASON EXTRACTION ─────────────────────────────────────────────────
# Used when a file has episode-only info and we need season from parent folder.
FOLDER_SEASON_PATTERNS = [
    # "(Season 01)" or "(Season 1)"
    r"\(?[Ss]eason\s*(?P<season>\d{1,2})\)?",
    # "S01" or "S3" standalone (followed by space, bracket, or end)
    r"\bS(?P<season>\d{1,2})(?:\s|\[|$)",
    # "04 Part 1" style (Anime Time Attack on Titan Season 04 Part 1)
    r"\b(?P<season>\d{2})\s+Part",
]

# ── TITLE CLEANING RULES ───────────────────────────────────────────────────────
# Applied IN ORDER to raw extracted titles.
# Each entry: (regex_to_find, replacement_string)
TITLE_CLEAN_RULES = [
    # Trailing year in parentheses that is premiere year, not movie year
    # e.g. "1923 (2022)" → "1923"  (TV shows only; skip for movies)
    # Applied conditionally in code for TV shows.
    (r'\s*\(\d{4}\)\s*$', ''),
    # Dots and underscores → spaces
    (r'[._]', ' '),
    # Collapse multiple spaces
    (r'\s{2,}', ' '),
    # Strip leading/trailing whitespace and separators
    (r'^[\s\-\.]+|[\s\-\.]+$', ''),
]
