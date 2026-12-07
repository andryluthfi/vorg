"""Reversible move journal (JSONL per session) + undo support."""
from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("vorg_nsfw")


class MoveJournal:
    """Append-only JSONL journal recording every move for safe rollback."""

    def __init__(self, runs_dir: Path, session_id: str):
        self.runs_dir = runs_dir
        self.session_id = session_id
        self.path = runs_dir / f"{session_id}.jsonl"

    def record(self, src: Path, dst: Path, kind: str = "move") -> None:
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": datetime.now().isoformat(),
            "kind": kind,
            "src": str(src),
            "dst": str(dst),
        }
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def latest_journal(runs_dir: Path) -> Optional[Path]:
    if not runs_dir.exists():
        return None
    files = sorted(runs_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def undo_session(runs_dir: Path, session: str) -> tuple[int, int]:
    """Reverse all moves in a journal (in reverse order). Returns (reverted, errors)."""
    if session == "latest":
        path = latest_journal(runs_dir)
    else:
        path = runs_dir / (session if session.endswith(".jsonl") else f"{session}.jsonl")
    if not path or not path.exists():
        raise FileNotFoundError(f"Journal not found: {session}")

    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            records.append(json.loads(line))

    reverted = errors = 0
    for rec in reversed(records):
        src = Path(rec["src"])
        dst = Path(rec["dst"])
        if not dst.exists():
            logger.warning(f"undo: destination missing, skipping: {dst}")
            continue
        try:
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
            reverted += 1
            # Clean up empty destination folder
            try:
                dst.parent.rmdir()
            except OSError:
                pass
        except Exception as e:
            logger.error(f"undo failed for {dst} -> {src}: {e}")
            errors += 1
    return reverted, errors
