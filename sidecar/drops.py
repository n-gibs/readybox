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


import sys


def _normalize_01(arr: np.ndarray) -> np.ndarray:
    """Min-max normalize to [0, 1]. Returns zeros if constant."""
    mn, mx = arr.min(), arr.max()
    if mx - mn < 1e-10:
        return np.zeros_like(arr)
    return (arr - mn) / (mx - mn)


def _extract_rms_beats(audio: AudioData, beat_frames: np.ndarray) -> np.ndarray:
    """Extract RMS energy aggregated to beat level."""
    rms = librosa.feature.rms(y=audio.y, hop_length=_HOP_LENGTH)[0]
    beat_rms = librosa.util.sync(rms[np.newaxis, :], beat_frames, aggregate=np.mean)[0]
    return beat_rms


def _extract_mfcc_beats(audio: AudioData, beat_frames: np.ndarray) -> np.ndarray:
    """Extract MFCCs (13 coefficients) aggregated to beat level."""
    mfcc = librosa.feature.mfcc(y=audio.y, sr=audio.sr, n_mfcc=13, hop_length=_HOP_LENGTH)
    # sync each coefficient independently: shape (13, n_beats)
    beat_mfcc = librosa.util.sync(mfcc, beat_frames, aggregate=np.mean)
    return beat_mfcc.T  # -> (n_beats, 13)


def _extract_kick_beats(
    audio_path: Path, beat_times: np.ndarray
) -> np.ndarray:
    """Extract kick drum activations aggregated to beat level using madmom.

    Returns array of shape (num_beats,) with max kick activation per beat window.
    """
    try:
        import madmom
        proc = madmom.features.drums.RNNDrumProcessor()
        activations = proc(str(audio_path))  # shape (N, 3): kick, snare, hihat
        kick_acts = activations[:, 0]
        kick_times = np.arange(len(kick_acts)) / 100.0  # madmom outputs at 100 fps
    except Exception as e:
        print(f"[drops] madmom kick extraction failed: {e}", file=sys.stderr)
        return np.zeros(len(beat_times))

    # Aggregate kick activations to beat windows (max in each window)
    beat_kick = np.zeros(len(beat_times))
    for i in range(len(beat_times)):
        t_start = beat_times[i]
        t_end = beat_times[i + 1] if i + 1 < len(beat_times) else t_start + 0.5
        mask = (kick_times >= t_start) & (kick_times < t_end)
        if mask.any():
            beat_kick[i] = kick_acts[mask].max()

    return beat_kick


def _compute_novelty(
    beat_rms: np.ndarray,
    beat_mfcc: np.ndarray,
    beat_kick: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute first-order difference novelty, normalized to [0, 1].

    Returns (rms_novelty, mfcc_novelty, kick_novelty), each shape (num_beats,).
    """
    # First-order difference
    rms_diff = np.diff(beat_rms, prepend=beat_rms[0])
    kick_diff = np.diff(beat_kick, prepend=beat_kick[0])

    # MFCC: L2 distance between consecutive beat vectors
    mfcc_shifted = np.roll(beat_mfcc, 1, axis=0)
    mfcc_shifted[0] = beat_mfcc[0]
    mfcc_diff = np.linalg.norm(beat_mfcc - mfcc_shifted, axis=1)

    return _normalize_01(rms_diff), _normalize_01(mfcc_diff), _normalize_01(kick_diff)


def extract_features(audio: AudioData, beat_grid: BeatGrid) -> TrackFeatures:
    """Compute all beat-synchronous features and novelty arrays for a track."""
    beat_frames = librosa.time_to_frames(
        beat_grid.beat_times, sr=audio.sr, hop_length=_HOP_LENGTH
    )

    beat_rms = _extract_rms_beats(audio, beat_frames)
    beat_mfcc = _extract_mfcc_beats(audio, beat_frames)
    beat_kick = _extract_kick_beats(audio.path, beat_grid.beat_times)

    # Trim to common length (sync may produce slightly different lengths)
    n = len(beat_grid.beat_times)
    beat_rms = beat_rms[:n] if len(beat_rms) >= n else np.pad(beat_rms, (0, n - len(beat_rms)))
    beat_mfcc = beat_mfcc[:n] if len(beat_mfcc) >= n else np.pad(beat_mfcc, ((0, n - len(beat_mfcc)), (0, 0)))
    beat_kick = beat_kick[:n]  # already sized to beat_times

    rms_novelty, mfcc_novelty, kick_novelty = _compute_novelty(beat_rms, beat_mfcc, beat_kick)

    return TrackFeatures(
        beat_rms=beat_rms,
        beat_mfcc=beat_mfcc,
        beat_kick=beat_kick,
        rms_novelty=rms_novelty,
        mfcc_novelty=mfcc_novelty,
        kick_novelty=kick_novelty,
    )
