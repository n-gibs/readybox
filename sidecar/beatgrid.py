from __future__ import annotations
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyrekordbox import Rekordbox6Database
from pyrekordbox.anlz import AnlzFile

def open_db() -> Rekordbox6Database:
    """Open the Rekordbox database, letting pyrekordbox auto-detect the path."""
    logging.getLogger("pyrekordbox.db6.database").setLevel(logging.ERROR)
    return Rekordbox6Database()


@dataclass
class BeatGrid:
    beat_times: np.ndarray    # timestamps in seconds, shape (N,)
    bpm: float                # track BPM
    beat_numbers: np.ndarray  # bar position 1-4, shape (N,), int8


def bar_one_indices(beat_grid: BeatGrid) -> np.ndarray:
    """Indices into beat_times where beat_number == 1 (bar downbeats)."""
    if not np.any(beat_grid.beat_numbers):
        # Fallback for unanalyzed tracks: assume 4/4 starting at index 0
        synthetic = np.tile([1, 2, 3, 4], len(beat_grid.beat_times) // 4 + 1)
        return np.where(synthetic[:len(beat_grid.beat_times)] == 1)[0]
    return np.where(beat_grid.beat_numbers == 1)[0]


class TrackNotFoundError(Exception):
    """Raised when a track is not found in the Rekordbox database."""


def get_rekordbox_paths(db: Rekordbox6Database) -> set[str]:
    """Load all track paths from the Rekordbox database into a set for fast lookup."""
    return {item.FolderPath for item in db.get_content() if item.FolderPath}


def check_rekordbox(
    track_path: Path,
    db: Rekordbox6Database | None = None,
) -> bool:
    """Check if a track exists in the Rekordbox database."""
    if db is None:
        db = open_db()
    return str(track_path) in get_rekordbox_paths(db)


def _find_content(db: Rekordbox6Database, track_path: Path):
    """Find a track's content entry in the Rekordbox database."""
    track_str = str(track_path)
    for item in db.get_content():
        if item.FolderPath and track_str in item.FolderPath:
            return item
    return None


def load_beatgrid(track_path: Path) -> BeatGrid:
    """Read the beatgrid for a track from the Rekordbox database."""
    from pyrekordbox.config import get_config
    db = open_db()
    content = _find_content(db, track_path)

    if content is None:
        raise TrackNotFoundError(
            f"Track not found in Rekordbox database: {track_path}\n"
            "Open Rekordbox, analyze the track, then re-run."
        )

    rb_db_dir = get_config("rekordbox6")["db_dir"]
    anlz_file_path = rb_db_dir / "share" / content.AnalysisDataPath.lstrip("/")
    anlz = AnlzFile.parse_file(str(anlz_file_path))

    pqtz = anlz["PQTZ"][0]
    beat_times = pqtz.get_times()
    beat_numbers = pqtz.get_beats()
    bpms = pqtz.get_bpms()
    bpm = float(bpms[0]) if len(bpms) > 0 else 0.0

    return BeatGrid(beat_times=beat_times, bpm=bpm, beat_numbers=beat_numbers)
