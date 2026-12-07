"""Copy-first staging: protect the source until a run fully succeeds.

Claimed top-level source items are COPIED into ``_Process`` and recorded in a
temp manifest; the library moves then run against those copies. Only after a
zero-error run are the original source items deleted. Anything that lands in the
source after the snapshot is never claimed, so it is neither processed nor
removed.
"""
from __future__ import annotations

import shutil
import logging
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Optional

from rich.markup import escape as esc

from . import store
from .config import Config
from .models import MediaFile
from .ui import console
from .mover import cleanup_empty_dirs

logger = logging.getLogger("organizer")


def manifest_path(run_id: str) -> Path:
    """Temp file that records which source items were claimed for a run."""
    return Path(tempfile.gettempdir()) / f"vorg_run_{run_id}.json"


def stage_to_process(cfg: Config, files: list[MediaFile]) -> Optional[dict]:
    """COPY every claimed top-level source item into ``_Process``.

    Returns the manifest dict (with each file's ``source`` remapped into
    ``_Process`` under ``_remapped_files``), or None if there was nothing to
    stage.
    """
    source, process = cfg.source, cfg.process

    # Claimed top-level items (name -> source path) drawn from the plan.
    claims: dict[str, Path] = {}
    for mf in files:
        if mf.dest is None:
            continue
        try:
            rel = mf.source.relative_to(source)
        except ValueError:
            continue
        claims.setdefault(rel.parts[0], source / rel.parts[0])
    if not claims:
        return None

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    process.mkdir(parents=True, exist_ok=True)

    manifest: dict = {
        "run_id": run_id, "created": datetime.now().isoformat(),
        "source": str(source), "process": str(process), "items": [],
    }

    staged_ok: set[str] = set()
    with console.status(f"[cyan]Copying {len(claims)} item(s) to _Process...[/]",
                        spinner="dots"):
        for name, src in sorted(claims.items()):
            dst = process / name
            rec = {"name": name, "src": str(src), "dst": str(dst),
                   "type": "dir" if src.is_dir() else "file", "status": "pending"}
            try:
                if dst.exists():   # leftover from an interrupted run — replace it
                    shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
                if src.is_dir():
                    shutil.copytree(src, dst)
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                rec["status"] = "copied"
                staged_ok.add(name)
            except Exception as e:
                rec["status"] = f"copy-failed: {e}"
                logger.error(f"Stage copy failed for {name}: {e}")
                console.print(f"  [red]COPY ERR[/]  {esc(name)}: {e}")
            manifest["items"].append(rec)

    # Remap each planned file onto its _Process copy; drop files whose top-level
    # item failed to copy (leave those originals untouched).
    remapped: list[MediaFile] = []
    for mf in files:
        if mf.dest is None:
            continue
        try:
            rel = mf.source.relative_to(source)
        except ValueError:
            continue
        if rel.parts[0] not in staged_ok:
            continue
        mf.source = process / rel
        remapped.append(mf)

    manifest["_remapped_files"] = remapped  # in-memory only, not serialized
    mpath = manifest_path(run_id)
    store.save_json(mpath, {k: v for k, v in manifest.items() if k != "_remapped_files"})
    logger.info(f"Staged {len(staged_ok)} item(s) to {process}; manifest {mpath}")
    console.print(f"  [dim]Staged {len(staged_ok)} item(s) → {esc(str(process))}[/]")
    console.print(f"  [dim]Manifest: {esc(str(mpath))}[/]\n")
    return manifest


def finalize_staging(cfg: Config, manifest: dict, had_errors: bool) -> None:
    """After moves: delete claimed source items only on a clean run."""
    source, process = cfg.source, cfg.process
    mpath = manifest_path(manifest["run_id"])

    if had_errors:
        console.print(
            "  [yellow]Errors occurred — source left untouched for safety.[/]\n"
            f"  [dim]Copies remain in {esc(str(process))}; manifest {esc(str(mpath))}[/]\n")
        return

    removed = 0
    for rec in manifest["items"]:
        if rec.get("status") != "copied":
            continue
        src, dst = Path(rec["src"]), Path(rec["dst"])
        try:
            if src.exists():
                shutil.rmtree(src) if src.is_dir() else src.unlink()
                removed += 1
        except Exception as e:
            logger.error(f"Failed to remove source {src}: {e}")
            console.print(f"  [red]Could not remove source[/] {esc(rec['name'])}: {e}")
        try:
            if dst.exists():
                shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
        except Exception as e:
            logger.debug(f"Leftover _Process copy {dst}: {e}")

    cleanup_empty_dirs(process)
    cleanup_empty_dirs(source)
    try:
        mpath.unlink()
    except OSError:
        pass
    console.print(f"  [green]Source cleaned:[/] removed {removed} processed item(s).\n")
