from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import librosa
import scipy.signal

from audio import AudioData
from beatgrid import BeatGrid, bar_one_indices
from boundaries import BoundaryCandidate, get_phrase_boundaries, snap_to_bar_one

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


@dataclass
class ScoredCandidate:
    beat_index: int
    time: float
    detr_confidence: float
    drop_score: float
    breakdown_score: float


def score_candidates(
    candidates: list[BoundaryCandidate],
    features: TrackFeatures,
) -> list[ScoredCandidate]:
    """Score each boundary candidate for drop and breakdown likelihood."""
    scored = []
    for c in candidates:
        i = c.beat_index
        if i >= len(features.rms_novelty):
            continue

        drop_score = (
            features.rms_novelty[i]
            * (1.0 - features.mfcc_novelty[i])
            * features.kick_novelty[i]
        )
        breakdown_score = features.rms_novelty[i] - 1.0

        scored.append(ScoredCandidate(
            beat_index=c.beat_index,
            time=c.time,
            detr_confidence=c.detr_confidence,
            drop_score=float(drop_score),
            breakdown_score=float(breakdown_score),
        ))
    return scored


def select_drops(
    scored: list[ScoredCandidate],
    beat_grid: BeatGrid,
    duration: float,
) -> tuple[DropCandidate, DropCandidate | None]:
    """Select Drop1 and Drop2 from scored candidates.

    Drop1: highest drop_score in [bar 16, 65% of track].
    Drop2: highest drop_score in [Drop1 + 32 bars, 90% of track].
    """
    total_beats = len(beat_grid.beat_times)
    min_beat = 64  # bar 16 = 64 beats
    max_beat_d1 = int(total_beats * 0.65)
    max_beat_d2 = int(total_beats * 0.90)
    min_gap_beats = 128  # 32 bars = 128 beats

    # Drop 1: highest drop_score in window, must be > 0
    d1_candidates = [
        s for s in scored
        if min_beat <= s.beat_index <= max_beat_d1 and s.drop_score > 0
    ]
    if not d1_candidates:
        raise NoDropDetectedError(
            "No drop candidate with positive drop_score in search window."
        )
    d1 = max(d1_candidates, key=lambda s: s.drop_score)

    # Drop 2: highest drop_score after Drop1 + 32 bars
    d2_candidates = [
        s for s in scored
        if s.beat_index >= d1.beat_index + min_gap_beats
        and s.beat_index <= max_beat_d2
        and s.drop_score > 0
    ]
    d2_scored = max(d2_candidates, key=lambda s: s.drop_score) if d2_candidates else None

    drop1 = DropCandidate(
        time=d1.time, beat_index=d1.beat_index, confidence=d1.drop_score
    )
    drop2 = (
        DropCandidate(
            time=d2_scored.time,
            beat_index=d2_scored.beat_index,
            confidence=d2_scored.drop_score,
        )
        if d2_scored
        else None
    )
    return drop1, drop2


def select_breakdown(
    scored: list[ScoredCandidate],
    drop1: DropCandidate,
    drop2: DropCandidate | None,
    beat_grid: BeatGrid | None,
) -> DropCandidate:
    """Select breakdown position between Drop1 and Drop2.

    Picks the candidate with the most negative rms_novelty (biggest energy drop).
    Re-snaps to bar-1 beat since breakdowns can start mid-phrase.
    """
    min_beat = drop1.beat_index + 16  # 4 bars after drop1
    if drop2:
        max_beat = drop2.beat_index
    elif beat_grid is not None:
        max_beat = int(len(beat_grid.beat_times) * 0.90)
    else:
        max_beat = int(drop1.beat_index * 1.5)

    # Clamp to valid range
    if beat_grid is not None:
        max_beat = min(max_beat, len(beat_grid.beat_times) - 1)

    window = [s for s in scored if min_beat <= s.beat_index <= max_beat]

    if not window:
        # Fallback: midpoint between drops
        mid_beat = min((drop1.beat_index + max_beat) // 2,
                       len(beat_grid.beat_times) - 1 if beat_grid else max_beat)
        if beat_grid is not None:
            mid_beat = snap_to_bar_one(
                float(beat_grid.beat_times[mid_beat]), beat_grid
            )
            return DropCandidate(
                time=float(beat_grid.beat_times[mid_beat]),
                beat_index=mid_beat,
                confidence=0.1,
            )
        return DropCandidate(time=0.0, beat_index=mid_beat, confidence=0.1)

    # Pick candidate with most negative breakdown_score (biggest energy drop)
    best = min(window, key=lambda s: s.breakdown_score)

    beat_idx = best.beat_index
    if beat_grid is not None:
        beat_idx = snap_to_bar_one(best.time, beat_grid)

    return DropCandidate(
        time=float(beat_grid.beat_times[beat_idx]) if beat_grid else best.time,
        beat_index=beat_idx,
        confidence=abs(best.breakdown_score),
    )


def fallback_candidates(
    features: TrackFeatures,
    beat_grid: BeatGrid,
) -> list[BoundaryCandidate]:
    """Generate boundary candidates from rms_novelty peaks at bar-1 beats.

    Used when CUE-DETR returns fewer than 2 candidates. No global height
    threshold — all local maxima are returned and Stage 3 scoring handles
    ranking (avoids second-half suppression per Argüello 2024).
    """
    bar_ones = bar_one_indices(beat_grid)
    valid = bar_ones[bar_ones < len(features.rms_novelty)]

    if len(valid) == 0:
        return []

    values = features.rms_novelty[valid]
    peaks, _ = scipy.signal.find_peaks(values, distance=8)

    return [
        BoundaryCandidate(
            beat_index=int(valid[p]),
            time=float(beat_grid.beat_times[valid[p]]),
            detr_confidence=0.0,
        )
        for p in peaks
    ]


def detect_drops(
    audio: AudioData,
    beat_grid: BeatGrid,
    sensitivity: str = "medium",
) -> tuple[DropCandidate, DropCandidate | None, TrackFeatures]:
    """Detect Drop1 and Drop2 in an EDM track.

    Stage 1: CUE-DETR phrase boundaries (or fallback if < 2 candidates).
    Stage 2: Beat-synchronous feature extraction.
    Stage 3: Score and select drops.
    """
    # Stage 2: features (computed first — needed for both main and fallback paths)
    features = extract_features(audio, beat_grid)

    # Stage 1: phrase boundaries
    candidates = get_phrase_boundaries(audio.path, beat_grid, sensitivity)

    # Fallback if CUE-DETR returns too few candidates
    if len(candidates) < 2:
        print(
            f"[drops] CUE-DETR returned {len(candidates)} candidates, "
            "using fallback peak picking.",
            file=sys.stderr,
        )
        fb = fallback_candidates(features, beat_grid)
        # Merge: keep DETR candidates + add fallback (dedup by beat_index)
        seen = {c.beat_index for c in candidates}
        for c in fb:
            if c.beat_index not in seen:
                candidates.append(c)
                seen.add(c.beat_index)

    # Stage 3: score and select
    scored = score_candidates(candidates, features)
    drop1, drop2 = select_drops(scored, beat_grid, audio.duration)

    return drop1, drop2, features


def detect_breakdown(
    audio: AudioData,
    beat_grid: BeatGrid,
    features: TrackFeatures,
    drop1: DropCandidate,
    drop2: DropCandidate | None,
) -> DropCandidate:
    """Detect the breakdown position between Drop1 and Drop2.

    Uses all bar-1 beats in the search window as candidates,
    scored by breakdown_score (negative rms_novelty = energy drop).
    Re-snaps to bar-1 (not 4-bar) since breakdowns can start mid-phrase.
    """
    # Generate candidates from all bar-1 beats between drops
    bar_ones = bar_one_indices(beat_grid)
    min_beat = drop1.beat_index + 16  # 4 bars after drop1
    max_beat = drop2.beat_index if drop2 else int(len(beat_grid.beat_times) * 0.90)
    max_beat = min(max_beat, len(beat_grid.beat_times) - 1)

    breakdown_candidates = [
        BoundaryCandidate(
            beat_index=int(bi),
            time=float(beat_grid.beat_times[bi]),
            detr_confidence=0.0,
        )
        for bi in bar_ones
        if min_beat <= bi < max_beat and bi < len(features.rms_novelty)
    ]

    scored = score_candidates(breakdown_candidates, features)
    return select_breakdown(scored, drop1, drop2, beat_grid)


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
    end_times = np.append(beat_times[1:], beat_times[-1] + 0.5)
    start_indices = np.searchsorted(kick_times, beat_times, side='left')
    end_indices = np.searchsorted(kick_times, end_times, side='left')

    beat_kick = np.zeros(len(beat_times))
    for i in range(len(beat_times)):
        if start_indices[i] < end_indices[i]:
            beat_kick[i] = kick_acts[start_indices[i]:end_indices[i]].max()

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
