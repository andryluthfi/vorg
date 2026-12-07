"""High-level orchestration: wire the pieces together and run a job.

``MediaOrganizer`` owns the config, cache, API client and enricher, and drives
the pipeline: scan → detect/enrich → plan → confirm → stage → move → finalize.
The heavy lifting lives in the focused modules this imports.
"""
from __future__ import annotations

import sys
import uuid
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

from rich.prompt import Confirm

from . import scanner, naming, detect, mover, staging
from . import patterns as pat
from .config import Config, load_config
from .store import MetadataCache
from .clients import ApiClient
from .enrich import Enricher
from .journal import MoveJournal
from .models import MediaFile
from .ui import console, print_header, display_plan, ask_unknown

# Force UTF-8 output on Windows terminals.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logger = logging.getLogger("organizer")


class MediaOrganizer:
    def __init__(self, config_path: Path, source_override: Optional[Path] = None):
        self.config_path = config_path
        self.cfg: Config = load_config(config_path, source_override)
        # Unclassified files for THIS run go to _Unknown/<date>-<session>/ so each
        # run's leftovers stay grouped and never mix with a previous run's.
        self.session_id = f"{datetime.now():%Y-%m-%d}-{uuid.uuid4().hex[:8]}"
        self.cfg.unknown = self.cfg.unknown / self.session_id
        self.cfg.duplicate = self.cfg.duplicate / self.session_id
        self.cache = MetadataCache(self.cfg.cache_file, self.cfg.tmdb_ttl, auto_flush_every=10)
        self.client = ApiClient(self.cache, tmdb_key=self.cfg.tmdb_key)
        self.enricher = Enricher(self.cfg, self.client)
        self.journal = MoveJournal(self.cfg.runs_dir, self.session_id)

    # ── Thin facades (stable API for tests / external callers) ──────────────

    detect_media = staticmethod(detect.detect_media)

    def _compute_dest(self, mf: MediaFile) -> Optional[Path]:
        return naming.compute_dest(self.cfg, mf)

    def _dest_matches_standard(self, mtype: str, dest: Path) -> bool:
        return naming.dest_matches_standard(self.cfg, mtype, dest)

    # ── Detection pipeline ──────────────────────────────────────────────────

    def _process_auto(self, source: Path, file_hint: str,
                      folder_hint: str, no_api: bool) -> MediaFile:
        """Auto-detect one file without any interactive prompts."""
        mf = MediaFile(source=source, hint=file_hint)
        mf.is_subtitle = source.suffix.lower() in pat.SUBTITLE_EXTENSIONS
        if mf.is_subtitle:
            # ".en" style code first; else a spelled-out language in the stem
            # ("4_English" → en), so subs matched directly off a folder hint still
            # carry their language into the final name.
            mf.lang_code = (detect.subtitle_lang(source)
                            or detect.lang_from_subtitle_name(source.stem))

        det = detect.detect_media(file_hint, folder_hint)
        if not det:
            cached = (self.cache.decisions.get(file_hint)
                      or self.cache.decisions.get(folder_hint))
            if cached and cached.get("type") != "skip":
                det = cached
                logger.info(f"Cached decision for '{file_hint}'")
            elif cached and cached.get("type") == "skip":
                mf.dest = self.cfg.unknown_dest(source)
                mf.skip_reason = "user-skipped-cached"
                return mf
        if not det:
            return mf   # handled in pass 2

        self.enricher.apply_detection(mf, det, no_api)
        return mf

    def process_all(self, items, no_api: bool = False, dry_run: bool = False) -> list[MediaFile]:
        from rich.progress import (Progress, SpinnerColumn, TextColumn, BarColumn,
                                    MofNCompleteColumn, TimeElapsedColumn)
        processed: list[MediaFile] = []
        unknowns: list[MediaFile] = []

        # Pass 1 — auto-detect.
        with Progress(
            SpinnerColumn(style="cyan"),
            TextColumn("[bold cyan]{task.description}[/]"),
            BarColumn(bar_width=38, style="cyan", complete_style="bright_cyan"),
            MofNCompleteColumn(), TimeElapsedColumn(),
            console=console, transient=True,
        ) as prog:
            task = prog.add_task("Detecting...", total=len(items))
            for source, file_hint, folder_hint in items:
                mf = self._process_auto(source, file_hint, folder_hint, no_api)
                if mf.media_type == "unknown" and not mf.skip_reason:
                    unknowns.append(mf)
                processed.append(mf)
                prog.advance(task)

        # Pass 2 — handle unknowns.
        if unknowns:
            if dry_run:
                for mf in unknowns:
                    if mf.dest is None:
                        mf.dest = self.cfg.unknown_dest(mf.source)
                        mf.skip_reason = "needs-classification"
                console.print(
                    f"\n  [bright_yellow]{len(unknowns):,}[/] file(s) could not be auto-classified."
                    "  Run without [bold]--dry-run[/] to classify them interactively.\n")
            else:
                console.print(f"\n  [bright_yellow]{len(unknowns):,}[/] file(s) need manual classification.\n")
                for mf in unknowns:
                    det = ask_unknown(mf.source, mf.hint, self.cache.decisions)
                    if det and det.get("type") != "skip":
                        self.enricher.apply_detection(mf, det, no_api)
                    else:
                        mf.dest = self.cfg.unknown_dest(mf.source)
                        mf.skip_reason = "user-skipped"

        # Pass 3 — infer subtitles from folder context.
        n_inferred = self.enricher.infer_subtitles(processed)
        if n_inferred:
            console.print(f"  [bright_cyan]{n_inferred:,}[/] subtitle(s) inferred from folder context.\n")

        self.cache.save()
        return processed

    # ── Main entry ──────────────────────────────────────────────────────────

    def run(self, dry_run: bool = False, no_api: bool = False,
            unknown_only: bool = False, stage: bool = True, yes: bool = False) -> None:
        print_header(self.cfg, dry_run=dry_run, stage=stage, no_api=no_api)

        with console.status("[cyan]Scanning source...[/]", spinner="dots"):
            items = scanner.scan(self.cfg.source)
        if not items:
            console.print("[yellow]Source is empty — nothing to process.[/]")
            return

        console.print(f"  Found [bold]{len(items):,}[/] media files.\n")
        files = self.process_all(items, no_api=no_api, dry_run=dry_run)
        console.print()
        display_plan(self.cfg, files, unknown_only=unknown_only)

        if dry_run:
            console.print("\n  [white]Dry-run complete. No files were moved.[/]\n")
            return

        if not yes:
            console.print()
            try:
                proceed = Confirm.ask("  Proceed with moves?", console=console, default=False)
            except EOFError:
                proceed = True   # non-interactive run: proceed automatically
            if not proceed:
                console.print("\n  [white]Cancelled — nothing was moved.[/]\n")
                self.cache.save()
                return

        console.print()
        if stage:
            manifest = staging.stage_to_process(self.cfg, files)
            if manifest is None:
                console.print("[yellow]Nothing to stage — nothing was moved.[/]")
            else:
                err = mover.execute(self.cfg, self.client, manifest["_remapped_files"],
                                    dry_run=False, journal=self.journal,
                                    cleanup_root=self.cfg.process)
                staging.finalize_staging(self.cfg, manifest, had_errors=err > 0)
        else:
            mover.execute(self.cfg, self.client, files, dry_run=False, journal=self.journal)
            mover.sweep_source(self.cfg)

        self.cache.save()


def setup_logging(log_file: Path, verbose: bool) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.FileHandler(log_file, encoding="utf-8")]
    if verbose:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=handlers,
    )


def main() -> None:
    from .cli import main as cli_main
    cli_main()


if __name__ == "__main__":
    main()
