from __future__ import annotations
import subprocess
from pathlib import Path
from uuid import uuid4

from pyrekordbox import Rekordbox6Database
from pyrekordbox.db6.tables import DjmdCue
from cues import CuePoint, COLOR_MAP


def is_rekordbox_running() -> bool:
    """Check if the Rekordbox process is running on macOS."""
    result = subprocess.run(
        ["pgrep", "-x", "rekordbox"],
        capture_output=True,
    )
    return result.returncode == 0


def write_hot_cues(
    track_path: Path,
    cue_points: list[CuePoint],
) -> None:
    """Write hot cue markers to the Rekordbox database.

    Raises:
        RuntimeError: If Rekordbox is currently running.
        ValueError: If the track is not found in the database or a cue color is invalid.
    """
    if is_rekordbox_running():
        raise RuntimeError(
            "Rekordbox is currently running. Please close it before saving cue points."
        )

    for cp in cue_points:
        if cp.color not in COLOR_MAP:
            raise ValueError(
                f"Unknown cue color {cp.color!r}. Valid colors: {list(COLOR_MAP)}"
            )

    db = Rekordbox6Database()

    content = None
    track_str = str(track_path)
    for item in db.get_content():
        if item.FolderPath and item.FolderPath == track_str:
            content = item
            break

    if content is None:
        raise ValueError(f"Track not found in Rekordbox database: {track_path}")

    # Delete existing cues for this track before writing new ones
    existing = db.get_cue(ContentID=content.ID) or []
    existing_list = list(existing)
    for row in existing_list:
        db.session.delete(row)

    for cp in cue_points:
        db.session.add(DjmdCue(
            ID=str(uuid4()),
            ContentID=content.ID,
            InMsec=int(cp.time * 1000),
            Kind=cp.number,
            Comment=cp.label,
            Color=COLOR_MAP[cp.color],
            ColorTableIndex=0,
        ))

    db.commit()
