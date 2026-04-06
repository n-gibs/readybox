from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import librosa
import scipy.signal

from audio import AudioData
from beatgrid import BeatGrid, bar_one_indices
from boundaries import BoundaryCandidate

_HOP_LENGTH = 512


@dataclass
class TrackFeatures:
    beat_rms: np.ndarray       # shape (num_beats,)
    beat_mfcc: np.ndarray      # shape (num_beats, 13)
    beat_kick: np.ndarray      # shape (num_beats,)
    rms_novelty: np.ndarray    # shape (num_beats,), normalized [0,1]
    mfcc_novelty: np.ndarray   # shape (num_beats,), normalized [0,1]
    kick_novelty: np.ndarray   # shape (num_beats,), normalized [0,1]


@dataclass
class DropCandidate:
    time: float
    beat_index: int
    confidence: float


class NoDropDetectedError(Exception):
    """Raised when no drop is found above the confidence threshold."""
