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
