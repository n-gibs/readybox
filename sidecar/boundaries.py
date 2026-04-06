from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from beatgrid import BeatGrid, bar_one_indices


@dataclass
class BoundaryCandidate:
    beat_index: int        # index into beat_grid.beat_times
    time: float            # beat_grid.beat_times[beat_index]
    detr_confidence: float # 0.0 for fallback-generated candidates


def snap_to_four_bar(
    timestamps: list[float],
    confidences: list[float],
    beat_grid: BeatGrid,
) -> list[BoundaryCandidate]:
    """Snap raw timestamps to nearest 4-bar boundary, dedup, sort ascending."""
    if not timestamps:
        return []

    bar_ones = bar_one_indices(beat_grid)
    four_bar = bar_ones[::4]  # every 4th bar-1 = every 16 beats
    four_bar_times = beat_grid.beat_times[four_bar]

    # Snap each timestamp to nearest 4-bar boundary
    best: dict[int, float] = {}  # beat_index -> best confidence
    for ts, conf in zip(timestamps, confidences):
        nearest_idx = int(np.argmin(np.abs(four_bar_times - ts)))
        beat_idx = int(four_bar[nearest_idx])
        if beat_idx not in best or conf > best[beat_idx]:
            best[beat_idx] = conf

    candidates = [
        BoundaryCandidate(
            beat_index=bi,
            time=float(beat_grid.beat_times[bi]),
            detr_confidence=conf,
        )
        for bi, conf in best.items()
    ]
    return sorted(candidates, key=lambda c: c.beat_index)


def snap_to_bar_one(timestamp: float, beat_grid: BeatGrid) -> int:
    """Snap a single timestamp to the nearest bar-1 beat. Returns beat index."""
    bar_ones = bar_one_indices(beat_grid)
    bar_one_times = beat_grid.beat_times[bar_ones]
    nearest_idx = int(np.argmin(np.abs(bar_one_times - timestamp)))
    return int(bar_ones[nearest_idx])
