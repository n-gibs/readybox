from __future__ import annotations
from dataclasses import dataclass

import numpy as np

from beatgrid import BeatGrid
from drops import DropCandidate

COLOR_MAP: dict[str, int] = {
    "green":  5,
    "yellow": 4,
    "orange": 3,
    "red":    2,
    "blue":   7,
}


@dataclass
class CuePoint:
    number: int
    color: str
    time: float
    beat_index: int
    label: str


def nearest_beat_index(time: float, beat_grid: BeatGrid) -> int:
    return int(np.argmin(np.abs(beat_grid.beat_times - time)))


def beat_at_offset(start_beat: int, offset: int, beat_grid: BeatGrid) -> int:
    return max(0, min(start_beat + offset, len(beat_grid.beat_times) - 1))


def calculate_cue_points(
    drop1: DropCandidate,
    drop2: DropCandidate | None,
    breakdown: DropCandidate,
    beat_grid: BeatGrid,
) -> list[CuePoint]:
    """Calculate all hot cue positions from detected events."""
    def _cue(number: int, color: str, beat_idx: int, label: str) -> CuePoint:
        return CuePoint(
            number=number,
            color=color,
            time=float(beat_grid.beat_times[beat_idx]),
            beat_index=beat_idx,
            label=label,
        )

    cues = [
        _cue(1, "green",  0, "Start"),
        _cue(2, "yellow", 32, "32"),
        _cue(3, "orange", beat_at_offset(drop1.beat_index, -64, beat_grid), "D1-64"),
        _cue(4, "red",    beat_at_offset(drop1.beat_index, -32, beat_grid), "D1-32"),
        _cue(5, "blue",   breakdown.beat_index, "Breakdown"),
    ]

    if drop2 is not None:
        cues += [
            _cue(6, "orange", beat_at_offset(drop2.beat_index, -64, beat_grid), "D2-64"),
            _cue(7, "red",    beat_at_offset(drop2.beat_index, -32, beat_grid), "D2-32"),
        ]

    return cues
