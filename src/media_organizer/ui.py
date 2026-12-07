"""All terminal rendering: the shared console, the run header, the plan tables,
and the interactive prompts. Kept separate so the organizing logic stays free of
presentation concerns.
"""
from __future__ import annotations

import sys
from pathlib import Path
from collections import defaultdict
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from rich.markup import escape as esc
from rich import box as rbox

from .config import Config
from .models import MediaFile

console = Console(highlight=False)


# ── Run header ──────────────────────────────────────────────────────────────

def print_header(cfg: Config, *, dry_run: bool, stage: bool, no_api: bool) -> None:
    mode_tag = "[bold yellow]DRY-RUN[/]" if dry_run else "[bold green]LIVE[/]"
    if no_api:
        api_tag = "[white]disabled  (--no-api)[/]"
    else:
        api_tag = "[bright_green]TMDB + AniList[/]" if cfg.tmdb_key else "[bright_yellow]TMDB: no key[/]  [bright_green]AniList[/]"

    stage_tag = "[dim](disabled)[/]" if (dry_run or not stage) else esc(str(cfg.process))
    header = (
        f"[dim]Source  [/]  {esc(str(cfg.source))}\n"
        f"[dim]Process [/]  {stage_tag}\n"
        f"[dim]Movies  [/]  {esc(str(cfg.movies))}\n"
        f"[dim]TV Shows[/]  {esc(str(cfg.tv_shows))}\n"
        f"[dim]Anime   [/]  {esc(str(cfg.anime))}\n"
        f"[dim]Mode    [/]  {mode_tag}\n"
        f"[dim]API     [/]  {api_tag}"
    )
    console.print(Panel(header, title="[bold]  Vorg · Media Organizer[/]",
                        border_style="bright_black", padding=(0, 2)))
    console.print()


# ── Plan display ────────────────────────────────────────────────────────────

def _seasons_str(seasons: dict) -> str:
    slist = sorted(seasons.keys())
    if len(slist) == 1 and slist[0] == 0:
        return "All"
    if len(slist) == 1:
        return f"Season {slist[0]}"
    if slist == list(range(slist[0], slist[-1] + 1)):
        return f"{slist[0]} – {slist[-1]}"
    return ", ".join(str(s) for s in slist)


def _episodes_table(groups: dict, name_style: str) -> Table:
    t = Table(box=rbox.SIMPLE_HEAD, show_header=True, header_style="bold white",
              pad_edge=False, show_edge=False)
    t.add_column("Show", style=name_style, min_width=28, no_wrap=True, max_width=38)
    t.add_column("Seasons", style="white", width=14)
    t.add_column("Episodes", style="white", width=9, justify="right")
    t.add_column("Files", style="white", width=7, justify="right")
    for show, seasons in sorted(groups.items()):
        ep_cnt   = sum(len([m for m in ml if not m.is_subtitle]) for ml in seasons.values())
        file_cnt = sum(len(ml) for ml in seasons.values())
        t.add_row(esc(show), _seasons_str(seasons), str(ep_cnt), str(file_cnt))
    return t


def display_plan(cfg: Config, files: list[MediaFile], unknown_only: bool = False) -> None:
    movies: dict = {}
    tv_groups: dict = defaultdict(lambda: defaultdict(list))
    anime_groups: dict = defaultdict(lambda: defaultdict(list))
    unknowns: list[MediaFile] = [mf for mf in files if mf.skip_reason]

    for mf in files:
        if mf.skip_reason:
            continue
        if mf.media_type == "movie":
            movies.setdefault((mf.official_movie_title or mf.movie_title, mf.year), []).append(mf)
        elif mf.media_type == "tvshow":
            tv_groups[mf.official_show_title or mf.show_title][mf.season].append(mf)
        elif mf.media_type == "anime":
            anime_groups[mf.official_show_title or mf.show_title][mf.season].append(mf)

    n_movie = sum(len(v) for v in movies.values())
    n_tv    = sum(len(ml) for s in tv_groups.values() for ml in s.values())
    n_anime = sum(len(ml) for s in anime_groups.values() for ml in s.values())

    if not unknown_only and movies:
        t = Table(box=rbox.SIMPLE_HEAD, show_header=True, header_style="bold white",
                  pad_edge=False, show_edge=False)
        t.add_column("Title", style="bright_cyan", min_width=32, no_wrap=True, max_width=44)
        t.add_column("Year", style="white", width=6, justify="right")
        t.add_column("Source file", style="white", no_wrap=True, max_width=38)
        for (title, year), mfl in sorted(movies.items()):
            t.add_row(esc(title), str(year) if year else "?", esc(mfl[0].source.name))
        console.print(Panel(t, title="[bold bright_cyan]  MOVIES[/]",
                            subtitle=f"[white]{len(movies):,} titles  ·  {n_movie:,} files[/white]",
                            title_align="left", subtitle_align="right",
                            border_style="bright_cyan", padding=(0, 1)))
        console.print()

    if not unknown_only and tv_groups:
        console.print(Panel(_episodes_table(tv_groups, "bright_green"),
                            title="[bold bright_green]  TV SHOWS[/]",
                            subtitle=f"[white]{len(tv_groups):,} shows  ·  {n_tv:,} files[/white]",
                            title_align="left", subtitle_align="right",
                            border_style="bright_green", padding=(0, 1)))
        console.print()

    if not unknown_only and anime_groups:
        console.print(Panel(_episodes_table(anime_groups, "bright_magenta"),
                            title="[bold bright_magenta]  ANIME[/]",
                            subtitle=f"[white]{len(anime_groups):,} shows  ·  {n_anime:,} files[/white]",
                            title_align="left", subtitle_align="right",
                            border_style="bright_magenta", padding=(0, 1)))
        console.print()

    if unknowns:
        if not unknown_only:
            console.print(
                f"  [bright_yellow]Run without [bold]--dry-run[/bold] to classify"
                f" [bold]{len(unknowns):,}[/bold] unrecognized files interactively.[/]\n")
        t = Table(box=rbox.SIMPLE_HEAD, show_header=True, header_style="bold white",
                  pad_edge=False, show_edge=False)
        t.add_column("Filename", style="bright_white", no_wrap=True, max_width=52)
        t.add_column("Location in queue", style="white", no_wrap=True, max_width=42)
        for mf in unknowns:
            try:
                loc = str(mf.source.parent.relative_to(cfg.source))
                if loc == ".":
                    loc = "(root)"
            except ValueError:
                loc = mf.source.parent.name
            t.add_row(esc(mf.source.name), esc(loc))
        console.print(Panel(t, title="[bold bright_yellow]  UNRECOGNIZED[/]",
                            subtitle=f"[white]{len(unknowns):,} files[/white]",
                            title_align="left", subtitle_align="right",
                            border_style="bright_yellow", padding=(0, 1)))
        console.print()

    total = n_movie + n_tv + n_anime + len(unknowns)
    parts: list[str] = []
    if n_movie: parts.append(f"[bright_cyan]{n_movie:,}[/]  movies")
    if n_tv:    parts.append(f"[bright_green]{n_tv:,}[/]  TV")
    if n_anime: parts.append(f"[bright_magenta]{n_anime:,}[/]  anime")
    if unknowns: parts.append(f"[bright_yellow]{len(unknowns):,}[/]  → _Unknown")
    summary = "    ".join(parts) + f"    [white]({total:,} total)[/]"
    if unknown_only:
        summary = f"[bright_yellow]{len(unknowns):,}[/] unrecognized  [white]out of {total:,} total[/]"
    console.print(Panel(summary, border_style="white", padding=(0, 2)))


# ── Interactive prompts ─────────────────────────────────────────────────────

def ask_unknown(source: Path, file_hint: str, decisions_cache: dict) -> Optional[dict]:
    # Non-interactive run (no console/keyboard): auto-skip to _Unknown.
    if not sys.stdin or not sys.stdin.isatty():
        decisions_cache[file_hint] = {"type": "skip"}
        return None
    hint_display = file_hint[:85] + ("..." if len(file_hint) > 85 else "")
    file_display = source.name[:85] + ("..." if len(source.name) > 85 else "")
    console.print(Panel(
        f"[dim]Hint :[/]  {esc(hint_display)}\n[dim]File :[/]  {esc(file_display)}",
        title="[bold yellow]  Unrecognized[/]", border_style="yellow", padding=(0, 2)))
    console.print("  [cyan]1[/]  Movie")
    console.print("  [green]2[/]  TV Show")
    console.print("  [dim]s[/]  Skip  [dim](move to _Unknown)[/]")
    console.print()

    while True:
        try:
            choice = Prompt.ask("  Choice", choices=["1", "2", "s"],
                                console=console, show_choices=False).strip().lower()
        except EOFError:
            decisions_cache[file_hint] = {"type": "skip"}
            return None
        if choice == "1":
            title = Prompt.ask("  [cyan]Movie title[/]", console=console)
            year_s = Prompt.ask("  [dim]Release year[/] [dim](Enter to skip)[/]",
                                default="", console=console)
            year = int(year_s) if year_s.isdigit() else 0
            det = {"type": "movie", "title": title.strip(), "year": year}
            decisions_cache[file_hint] = det
            return det
        if choice == "2":
            title = Prompt.ask("  [green]TV Show title[/]", console=console)
            season_s = Prompt.ask("  [dim]Season[/]", default="1", console=console)
            episode_s = Prompt.ask("  [dim]Episode[/] [dim](0 = season pack)[/]",
                                   default="0", console=console)
            season  = int(season_s)  if season_s.isdigit()  else 1
            episode = int(episode_s) if episode_s.isdigit() else 0
            det = {"type": "tvshow", "title": title.strip(), "season": season,
                   "episode": episode, "episode_end": 0, "episode_title": "",
                   "is_season_pack": episode == 0}
            decisions_cache[file_hint] = det
            return det
        if choice == "s":
            decisions_cache[file_hint] = {"type": "skip"}
            return None


def ask_duplicate(dest: Path) -> str:
    console.print(Panel(f"[dim]Already exists:[/]  {esc(dest.name)}",
                        title="[bold yellow]  Duplicate[/]", border_style="yellow",
                        padding=(0, 2)))
    console.print("  [dim]s[/]  Skip  [dim](keep existing)[/]")
    console.print("  [dim]o[/]  Overwrite")
    console.print("  [dim]r[/]  Rename  [dim](keep both)[/]")
    console.print()
    return Prompt.ask("  Choice", choices=["s", "o", "r"],
                      console=console, show_choices=False)
