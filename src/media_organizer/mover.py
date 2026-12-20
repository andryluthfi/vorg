"""Execute the planned moves into the clean library."""
from __future__ import annotations

import os
import stat
import shutil
import logging
from pathlib import Path
from typing import Optional

from rich.progress import (Progress, SpinnerColumn, TextColumn, BarColumn,
                           MofNCompleteColumn, TimeElapsedColumn)
from rich.panel import Panel
from rich.markup import escape as esc

from . import scanner
from .config import Config
from .clients import ApiClient
from .journal import MoveJournal
from .models import MediaFile
from .ui import console, ask_duplicate

logger = logging.getLogger("organizer")


def _clear_readonly(path: Path) -> None:
    """Clear Windows read-only attribute so move/unlink never hits [WinError 5]."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def _safe_move(src: Path, dst: Path) -> None:
    """Move ``src`` to ``dst``, clearing read-only bits first so cross-drive
    ``shutil.move`` on Windows can unlink the source cleanly."""
    _clear_readonly(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))


def sweep_source(cfg: Config) -> tuple[int, int]:
    """Empty the source after the library moves: delete pure junk, relocate every
    remaining file to the run's ``_Unknown`` folder, and drop empty dirs.

    This is what guarantees an empty ``_Queue``: files the scan never touched
    (loose images, PDFs, archives) and leftover cruft don't get stranded.
    Returns ``(deleted, relocated)``.
    """
    root = cfg.source
    deleted = relocated = 0
    for f in [p for p in root.rglob("*") if p.is_file()]:
        try:
            if scanner.is_junk(f):
                _clear_readonly(f)
                f.unlink()
                deleted += 1
            else:
                dest = cfg.unknown_dest(f)
                _safe_move(f, dest)
                relocated += 1
        except Exception as e:
            logger.error(f"Sweep failed for {f}: {e}")
    cleanup_empty_dirs(root)
    if deleted or relocated:
        console.print(f"  [dim]Swept source:[/] deleted {deleted} junk, "
                      f"relocated {relocated} leftover → _Unknown.\n")
    return deleted, relocated


def cleanup_empty_dirs(root: Path) -> None:
    """Remove empty subdirectories left after moving files out."""
    for dirpath in sorted(root.rglob("*"), reverse=True):
        if dirpath.is_dir():
            try:
                dirpath.rmdir()  # only removes if empty
                logger.debug(f"Removed empty dir: {dirpath}")
            except OSError:
                pass


def _sort_quality_first(files: list[MediaFile]) -> list[MediaFile]:
    """Order actionable files so when multiple copies target the same library
    destination (e.g. 1080p + 2160p of the same movie in one queue), the
    largest/highest-quality video is moved first and the smaller duplicate is
    safely routed to ``_Duplicate``."""
    def _key(mf: MediaFile) -> tuple[int, int]:
        try:
            size = mf.source.stat().st_size
        except OSError:
            size = 0
        # Process videos before subtitles, largest file size first
        return (1 if mf.is_subtitle else 0, -size)
    return sorted(files, key=_key)


def execute(cfg: Config, client: ApiClient, files: list[MediaFile], *,
            dry_run: bool, journal: Optional[MoveJournal] = None,
            cleanup_root: Optional[Path] = None) -> int:
    """Move planned files to their destinations. Returns the error count."""
    ok = err = skip = 0
    actionable = _sort_quality_first([mf for mf in files if mf.dest is not None])

    with Progress(
        SpinnerColumn(style="green"),
        TextColumn("[bold green]{task.description}[/]"),
        BarColumn(bar_width=36, style="green", complete_style="bright_green"),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
    ) as prog:
        task = prog.add_task("Moving files...", total=len(actionable))

        for mf in actionable:
            dest = mf.dest
            if dry_run:
                logger.info(f"[DRY-RUN] {mf.source.name}")
                ok += 1
                prog.advance(task)
                continue

            if dest.exists():
                # Auto-upgrade: when incoming video is strictly larger than the
                # existing library copy (e.g. 4K REMUX replacing 1080p), keep the
                # highest-quality copy in the library and archive the older smaller
                # copy to _Duplicate.
                try:
                    incoming_sz = mf.source.stat().st_size
                    existing_sz = dest.stat().st_size
                except OSError:
                    incoming_sz = existing_sz = 0
                if (
                    not mf.is_subtitle
                    and cfg.upgrade_higher_quality
                    and incoming_sz > existing_sz
                ):
                    try:
                        old_dup = cfg.duplicate / "replaced-lower-quality" / dest.name
                        _safe_move(dest, old_dup)
                        if journal:
                            journal.record(dest, old_dup, kind="replaced-lower-quality")
                        logger.info(
                            f"Upgrading {dest.name}: {existing_sz:,}B -> {incoming_sz:,}B"
                        )
                    except Exception as e:
                        logger.error(f"Upgrade backup failed for {dest.name}: {e}")
                        err += 1
                        prog.advance(task)
                        continue
                else:
                    choice = ask_duplicate(dest) if cfg.ask_dup else "s"
                    if choice == "s":
                        try:
                            dd = cfg.duplicate_dest(mf.source)
                            _safe_move(mf.source, dd)
                            if journal:
                                journal.record(mf.source, dd, kind="duplicate")
                            logger.info(f"Duplicate -> {dd}")
                        except Exception as e:
                            logger.error(f"Duplicate move failed {mf.source.name}: {e}")
                        skip += 1
                        prog.advance(task)
                        continue
                    if choice == "r":
                        stem, sfx, i = dest.stem, dest.suffix, 2
                        while dest.exists():
                            dest = dest.with_name(f"{stem}.{i}{sfx}")
                            i += 1

            try:
                _safe_move(mf.source, dest)
                if journal:
                    journal.record(mf.source, dest, kind="move")
                logger.info(f"Moved: {mf.source.name}")
                ok += 1
            except Exception as e:
                logger.error(f"FAILED: {mf.source.name}: {e}")
                console.print(f"  [red]ERR[/]  {esc(mf.source.name)}: {e}")
                err += 1
            prog.advance(task)

    if not dry_run:
        parts = []
        if ok:   parts.append(f"[green]{ok:,} moved[/]")
        if skip: parts.append(f"[dim]{skip:,} skipped[/]")
        if err:  parts.append(f"[red]{err:,} errors[/]")
        console.print(Panel("    ".join(parts), border_style="bright_black", padding=(0, 2)))
        cleanup_empty_dirs(cleanup_root if cleanup_root is not None else cfg.source)
    return err
