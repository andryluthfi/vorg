"""Command-line entry point for Vorg (Movies, TV Shows, Anime)."""
from __future__ import annotations

import argparse
from pathlib import Path

from .config import DEFAULT_CONFIG_PATH
from .journal import undo_session
from .organizer import MediaOrganizer, setup_logging
from .ui import console


def main() -> None:
    ap = argparse.ArgumentParser(
        prog="vorg",
        description="Vorg — organize Movies, TV Shows, and Anime using TMDB, AniList, and Wikipedia.",
    )
    ap.add_argument("--dry-run", action="store_true", help="Show plan without moving files")
    ap.add_argument("--no-api", action="store_true", help="Skip TMDB/AniList/Wikipedia lookups")
    ap.add_argument("--unknown-only", action="store_true", help="Show only unrecognized files (implies --dry-run)")
    ap.add_argument("--config", default=None, help="Path to YAML config (default: ~/.config/vorg.yaml)")
    ap.add_argument("--source", default=None, help="Folder to tidy up (overrides paths.source in config)")
    ap.add_argument("--no-stage", action="store_true", help="Move directly from source instead of staging via _Process")
    ap.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")
    ap.add_argument("--undo", default=None, metavar="SESSION", help="Undo a previous run ('latest' or session ID)")
    ap.add_argument("--verbose", "-v", action="store_true", help="Print debug info to console")
    args = ap.parse_args()
    if args.unknown_only:
        args.dry_run = True

    if args.config:
        config_path = Path(args.config).expanduser()
        if not config_path.is_absolute():
            cwd_cfg = Path.cwd() / config_path
            config_path = cwd_cfg if cwd_cfg.exists() else config_path.resolve()
    else:
        config_path = DEFAULT_CONFIG_PATH

    source = Path(args.source).expanduser() if args.source else None
    org = MediaOrganizer(config_path, source_override=source)
    setup_logging(org.cfg.log_file, args.verbose)

    if args.undo:
        reverted, errors = undo_session(org.cfg.runs_dir, args.undo)
        console.print(f"  [green]Reverted {reverted:,} move(s)[/] ([red]{errors:,} errors[/]).")
        return

    try:
        org.run(
            dry_run=args.dry_run,
            no_api=args.no_api,
            unknown_only=args.unknown_only,
            stage=not args.no_stage,
            yes=args.yes,
        )
    except KeyboardInterrupt:
        print("\n\nInterrupted — cache saved.")
        org.cache.save()
