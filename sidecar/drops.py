from __future__ import annotations
from dataclasses import dataclass

import numpy as np
import librosa
import scipy.signal

from audio import AudioData
from beatgrid import BeatGrid, bar_one_indices

# STFT parameters
_HOP_LENGTH = 512

# Novelty curve feature weights (must sum to 1.0)
_W_MEL_FLUX = 0.35
_W_CONTRAST = 0.40
_W_ONSET = 0.25


def _normalize(arr: np.ndarray) -> np.ndarray:
    max_val = arr.max()
    if max_val == 0:
        return arr
    return arr / max_val


@dataclass
class NoveltyResult:
    curve: np.ndarray         # combined beat-level novelty score (normalized to [0,1])
    curve_raw: np.ndarray     # pre-normalization weighted sum (retains signal amplitude)
    beat_times: np.ndarray    # timestamp for each beat
    beat_onset: np.ndarray    # per-beat onset strength (reused by breakdown Phase 1)
    beat_contrast: np.ndarray # per-beat spectral contrast band 0 (reused by breakdown Phase 1)


def compute_novelty_curve(audio: AudioData, beat_grid: BeatGrid) -> NoveltyResult:
    """Compute a beat-synchronous novelty curve using mel-flux, spectral contrast, and onset strength."""
    beat_frames = librosa.time_to_frames(
        beat_grid.beat_times, sr=audio.sr, hop_length=_HOP_LENGTH
    )

    # --- Mel-flux: half-wave rectified L2 diff on mel-spectrogram ---
    mel = librosa.feature.melspectrogram(
        y=audio.y, sr=audio.sr, hop_length=_HOP_LENGTH, n_mels=128
    )
    mel_db = librosa.power_to_db(mel, ref=np.max)
    diff = np.diff(mel_db, axis=1, prepend=mel_db[:, :1])
    diff = np.maximum(diff, 0)  # half-wave rectify per band before norm
    flux = np.linalg.norm(diff, axis=0)
    beat_flux = librosa.util.sync(flux[np.newaxis, :], beat_frames, aggregate=np.max)[0]

    # --- Spectral contrast band 0 ---
    contrast = librosa.feature.spectral_contrast(
        y=audio.y, sr=audio.sr, hop_length=_HOP_LENGTH
    )
    contrast_band0 = contrast[0]  # lowest frequency sub-band
    beat_contrast = librosa.util.sync(
        contrast_band0[np.newaxis, :], beat_frames, aggregate=np.mean
    )[0]

    # --- Onset strength ---
    onset = librosa.onset.onset_strength(y=audio.y, sr=audio.sr, hop_length=_HOP_LENGTH)
    beat_onset = librosa.util.sync(onset[np.newaxis, :], beat_frames, aggregate=np.max)[0]

    # --- Combine and normalize ---
    min_len = min(len(beat_flux), len(beat_contrast), len(beat_onset), len(beat_grid.beat_times))
    beat_flux = beat_flux[:min_len]
    beat_contrast = beat_contrast[:min_len]
    beat_onset = beat_onset[:min_len]

    # Scale by signal RMS so curve_raw retains amplitude information.
    # This allows _compute_threshold to produce higher thresholds for louder signals.
    signal_rms = float(np.sqrt(np.mean(audio.y.astype(np.float64) ** 2)))

    curve_raw = signal_rms * (
        _W_MEL_FLUX * _normalize(beat_flux)
        + _W_CONTRAST * _normalize(beat_contrast)
        + _W_ONSET * _normalize(beat_onset)
    )
    curve = _normalize(curve_raw)

    beat_times = beat_grid.beat_times[:min_len]

    return NoveltyResult(
        curve=curve,
        curve_raw=curve_raw,
        beat_times=beat_times,
        beat_onset=beat_onset,
        beat_contrast=beat_contrast,
    )


# Adaptive threshold k-sigma multipliers per sensitivity level
_SENSITIVITY_K: dict[str, float] = {
    "low":    2.5,
    "medium": 1.8,
    "high":   1.2,
}


def _compute_threshold(curve: np.ndarray, sensitivity: str) -> float:
    """Compute adaptive threshold: mean + k * std.

    Pass the pre-normalization raw curve so the threshold scales with signal amplitude.
    """
    k = _SENSITIVITY_K[sensitivity]
    return float(curve.mean() + k * curve.std())


@dataclass
class DropCandidate:
    time: float
    beat_index: int
    confidence: float


class NoDropDetectedError(Exception):
    """Raised when no drop is found above the confidence threshold."""


def _find_drop_candidates(
    curve: np.ndarray,
    curve_raw: np.ndarray,
    beat_times: np.ndarray,
    beat_grid: BeatGrid,
    threshold: float,
    search_start: float,
    search_end: float,
) -> list[DropCandidate]:
    """Find drop candidates restricted to bar-1 beats within a time window.

    Peak detection runs on curve_raw (retains signal amplitude, matches threshold scale).
    Confidence is computed from the normalized curve.
    """
    from scipy.signal import find_peaks

    bar_ones = bar_one_indices(beat_grid)

    # Filter bar-1 indices to those within the search window and curve bounds
    min_len = min(len(curve), len(curve_raw))
    valid = bar_ones[
        (bar_ones < min_len)
        & (beat_grid.beat_times[bar_ones] >= search_start)
        & (beat_grid.beat_times[bar_ones] <= search_end)
    ]

    if len(valid) == 0:
        return []

    bar_one_values = curve_raw[valid]

    # Pad with sentinel zeros so find_peaks can detect edge bar-1 beats
    padded = np.concatenate([[0], bar_one_values, [0]])

    peaks, _ = find_peaks(
        padded,
        height=threshold,
        distance=8,
        prominence=0.15,
    )

    # Shift indices back to account for the leading sentinel
    peaks = peaks - 1
    # Filter out any invalid indices (shouldn't happen with valid data)
    valid_peaks = peaks[(peaks >= 0) & (peaks < len(valid))]

    candidates = [
        DropCandidate(
            time=float(beat_times[valid[p]]),
            beat_index=int(valid[p]),
            confidence=float(curve[valid[p]] / curve.max()) if curve.max() > 0 else 0.0,
        )
        for p in valid_peaks
    ]
    return sorted(candidates, key=lambda c: c.confidence, reverse=True)


def _bars_to_seconds(bars: int, bpm: float) -> float:
    return bars * 4 * 60.0 / bpm


def detect_drops(
    audio: AudioData,
    beat_grid: BeatGrid,
    sensitivity: str = "medium",
) -> tuple[DropCandidate, DropCandidate | None, NoveltyResult]:
    """Detect the first and second drops in an EDM track."""
    novelty = compute_novelty_curve(audio, beat_grid)

    # Compute threshold from bar-1 beats in the drop1 search window only,
    # so it adapts to candidate values rather than the global signal distribution.
    bar_ones = bar_one_indices(beat_grid)
    search_end1 = audio.duration * 0.55
    window_bar_ones = bar_ones[
        (bar_ones < len(novelty.curve_raw))
        & (beat_grid.beat_times[bar_ones] >= 15.0)
        & (beat_grid.beat_times[bar_ones] <= search_end1)
    ]
    window_values = novelty.curve_raw[window_bar_ones] if len(window_bar_ones) > 0 else novelty.curve_raw
    threshold = _compute_threshold(window_values, sensitivity)

    drop1_search_start = _bars_to_seconds(16, beat_grid.bpm)
    drop1_candidates = _find_drop_candidates(
        novelty.curve, novelty.curve_raw, novelty.beat_times, beat_grid,
        threshold=threshold,
        search_start=drop1_search_start,
        search_end=audio.duration * 0.65,
    )
    if not drop1_candidates:
        raise NoDropDetectedError(
            f"No drop detected above adaptive threshold ({threshold:.3f}). "
            "Try higher sensitivity."
        )
    drop1 = drop1_candidates[0]

    min_gap = _bars_to_seconds(32, beat_grid.bpm)
    drop2_candidates = _find_drop_candidates(
        novelty.curve, novelty.curve_raw, novelty.beat_times, beat_grid,
        threshold=threshold,
        search_start=drop1.time + min_gap,
        search_end=audio.duration * 0.90,
    )
    drop2 = drop2_candidates[0] if drop2_candidates else None

    return drop1, drop2, novelty


# Breakdown detection constants
_ONSET_DENSITY_WINDOW = 4       # beats per window for density calculation
_ONSET_DENSITY_THRESHOLD = 0.5  # fraction of beats with onsets below this = breakdown
_VOCAL_ONSET_RISE_RATIO = 1.3   # harm energy must rise above this * region mean
_VOCAL_LOW_HZ = 300
_VOCAL_HIGH_HZ = 3000


def _snap_to_bar_start(beat_idx: int, beat_grid: BeatGrid) -> int:
    """Return the bar-1 beat index for the bar containing beat_idx."""
    bar_ones = bar_one_indices(beat_grid)
    preceding = bar_ones[bar_ones <= beat_idx]
    return int(preceding[-1]) if len(preceding) > 0 else beat_idx


def detect_breakdown(
    audio: AudioData,
    beat_grid: BeatGrid,
    novelty: NoveltyResult,
    drop1: DropCandidate,
    drop2: DropCandidate | None,
) -> DropCandidate:
    """Detect the breakdown (vocal onset) between Drop 1 and Drop 2.

    Phase 1: Locate breakdown region via onset density dropout.
    Phase 2: Find vocal onset within that region using HPSS + bandpass.
    """
    search_end_time = drop2.time if drop2 else audio.duration * 0.90
    search_start_time = drop1.time + _bars_to_seconds(4, beat_grid.bpm)

    # --- Phase 1: onset density dropout ---
    onset_thresh = novelty.beat_onset.mean()
    onset_active = (novelty.beat_onset > onset_thresh).astype(float)

    kernel = np.ones(_ONSET_DENSITY_WINDOW) / _ONSET_DENSITY_WINDOW
    onset_density = np.convolve(onset_active, kernel, mode="same")

    # Find first beat in search window where density drops
    min_len = len(onset_density)
    bt = beat_grid.beat_times[:min_len]
    search_mask = (bt >= search_start_time) & (bt <= search_end_time)

    low_density = (onset_density < _ONSET_DENSITY_THRESHOLD) & search_mask
    if not low_density.any():
        # Fallback: midpoint between drops
        mid_time = (drop1.time + search_end_time) / 2.0
        mid_idx = int(np.argmin(np.abs(beat_grid.beat_times - mid_time)))
        bar1_idx = _snap_to_bar_start(mid_idx, beat_grid)
        return DropCandidate(
            time=float(beat_grid.beat_times[bar1_idx]),
            beat_index=bar1_idx,
            confidence=0.1,
        )

    breakdown_start_beat = int(np.argmax(low_density))
    breakdown_start_time = float(beat_grid.beat_times[breakdown_start_beat])

    # Find end of breakdown region (density recovers or search window ends)
    remaining = onset_density[breakdown_start_beat:]
    high_again = remaining >= _ONSET_DENSITY_THRESHOLD
    if high_again.any():
        breakdown_end_beat = breakdown_start_beat + int(np.argmax(high_again))
    else:
        breakdown_end_beat = min(
            int(np.argmin(np.abs(beat_grid.beat_times - search_end_time))),
            min_len - 1,
        )
    breakdown_end_time = float(beat_grid.beat_times[min(breakdown_end_beat, len(beat_grid.beat_times) - 1)])

    # --- Phase 2: HPSS on breakdown segment for vocal onset ---
    breakdown_start_sample = librosa.time_to_samples(breakdown_start_time, sr=audio.sr)
    breakdown_end_sample = librosa.time_to_samples(breakdown_end_time, sr=audio.sr)

    # Clamp to audio bounds
    breakdown_start_sample = max(0, int(breakdown_start_sample))
    breakdown_end_sample = min(len(audio.y), int(breakdown_end_sample))

    y_segment = audio.y[breakdown_start_sample:breakdown_end_sample]

    if len(y_segment) < _HOP_LENGTH * 2:
        # Segment too short for meaningful HPSS — use breakdown start
        bar1_idx = _snap_to_bar_start(breakdown_start_beat, beat_grid)
        return DropCandidate(
            time=float(beat_grid.beat_times[bar1_idx]),
            beat_index=bar1_idx,
            confidence=0.3,
        )

    y_harm, _ = librosa.effects.hpss(y_segment)
    sos = scipy.signal.butter(
        4, [_VOCAL_LOW_HZ, _VOCAL_HIGH_HZ], btype="bandpass", fs=audio.sr, output="sos"
    )
    y_harm_filtered = scipy.signal.sosfilt(sos, y_harm)
    harm_rms = librosa.feature.rms(y=y_harm_filtered, hop_length=_HOP_LENGTH)[0]

    # Map to beat indices within breakdown window
    breakdown_beats = np.arange(breakdown_start_beat, min(breakdown_end_beat + 1, len(beat_grid.beat_times)))
    segment_beat_times = beat_grid.beat_times[breakdown_beats] - breakdown_start_time
    segment_beat_frames = librosa.time_to_frames(
        segment_beat_times, sr=audio.sr, hop_length=_HOP_LENGTH
    )

    if len(segment_beat_frames) < 2 or len(harm_rms) < 2:
        bar1_idx = _snap_to_bar_start(breakdown_start_beat, beat_grid)
        return DropCandidate(
            time=float(beat_grid.beat_times[bar1_idx]),
            beat_index=bar1_idx,
            confidence=0.3,
        )

    beat_harm = librosa.util.sync(harm_rms[np.newaxis, :], segment_beat_frames)[0]

    # Find first beat where harmonic energy rises above threshold
    region_mean = beat_harm.mean()
    rise_threshold = region_mean * _VOCAL_ONSET_RISE_RATIO

    vocal_onset_mask = beat_harm > rise_threshold
    if vocal_onset_mask.any():
        local_idx = int(np.argmax(vocal_onset_mask))
        if local_idx < len(breakdown_beats):
            vocal_beat_idx = int(breakdown_beats[local_idx])
        else:
            vocal_beat_idx = breakdown_start_beat
        confidence = float(beat_harm[local_idx] / beat_harm.max()) if beat_harm.max() > 0 else 0.5
    else:
        # No clear vocal onset — use breakdown start
        vocal_beat_idx = breakdown_start_beat
        confidence = 0.2

    # Snap backward to bar-1
    bar1_idx = _snap_to_bar_start(vocal_beat_idx, beat_grid)

    return DropCandidate(
        time=float(beat_grid.beat_times[bar1_idx]),
        beat_index=bar1_idx,
        confidence=confidence,
    )
