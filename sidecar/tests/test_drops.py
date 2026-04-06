import numpy as np
import pytest
from drops import (
    compute_novelty_curve,
    NoveltyResult,
    detect_drops,
    detect_breakdown,
    DropCandidate,
)
from beatgrid import bar_one_indices

from conftest import AUTOCUE_DROP1_TIME, AUTOCUE_DROP2_TIME, AUTOCUE_BREAKDOWN_TIME


def test_novelty_curve_returns_novelty_result(synthetic_audio, beat_grid):
    result = compute_novelty_curve(synthetic_audio, beat_grid)
    assert isinstance(result, NoveltyResult)
    assert result.curve.ndim == 1
    assert result.beat_times.ndim == 1
    assert len(result.curve) == len(result.beat_times)


def test_novelty_curve_length_matches_beats(synthetic_audio, beat_grid):
    result = compute_novelty_curve(synthetic_audio, beat_grid)
    # Length should be close to number of beats (librosa.util.sync may differ by 1)
    assert abs(len(result.curve) - len(beat_grid.beat_times)) <= 1


def test_novelty_curve_normalized(synthetic_audio, beat_grid):
    result = compute_novelty_curve(synthetic_audio, beat_grid)
    assert result.curve.min() >= 0.0
    assert result.curve.max() <= 1.0 + 1e-6


def test_novelty_curve_peaks_near_drops(synthetic_audio, beat_grid):
    result = compute_novelty_curve(synthetic_audio, beat_grid)
    top_5_indices = np.argsort(result.curve)[-5:]
    top_5_times = result.beat_times[top_5_indices]

    near_drop1 = any(abs(t - AUTOCUE_DROP1_TIME) < 2.0 for t in top_5_times)
    near_drop2 = any(abs(t - AUTOCUE_DROP2_TIME) < 2.0 for t in top_5_times)

    assert near_drop1, f"No top-5 peak near drop1. Top peaks at: {sorted(top_5_times)}"
    assert near_drop2, f"No top-5 peak near drop2. Top peaks at: {sorted(top_5_times)}"


def test_novelty_result_has_intermediate_features(synthetic_audio, beat_grid):
    result = compute_novelty_curve(synthetic_audio, beat_grid)
    assert result.beat_onset.ndim == 1
    assert result.beat_contrast.ndim == 1
    assert len(result.beat_onset) == len(result.curve)
    assert len(result.beat_contrast) == len(result.curve)


def test_adaptive_threshold_scales_with_signal(synthetic_audio, beat_grid):
    """Louder signal produces higher threshold than quieter signal."""
    from drops import _compute_threshold

    result = compute_novelty_curve(synthetic_audio, beat_grid)
    threshold_med = _compute_threshold(result.curve_raw, "medium")

    # Scale down signal — threshold should decrease proportionally
    quiet_audio = synthetic_audio.__class__(
        y=synthetic_audio.y * 0.1,
        sr=synthetic_audio.sr,
        duration=synthetic_audio.duration,
        path=synthetic_audio.path,
    )
    quiet_result = compute_novelty_curve(quiet_audio, beat_grid)
    threshold_quiet = _compute_threshold(quiet_result.curve_raw, "medium")

    assert threshold_quiet < threshold_med


def test_drop1_lands_on_bar_one(synthetic_audio, beat_grid):
    drop1, _, _novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert beat_grid.beat_numbers[drop1.beat_index] == 1, (
        f"Drop 1 at beat_index {drop1.beat_index} has beat_number "
        f"{beat_grid.beat_numbers[drop1.beat_index]}, expected 1"
    )


def test_drop2_lands_on_bar_one(synthetic_audio, beat_grid):
    _, drop2, _novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert drop2 is not None
    assert beat_grid.beat_numbers[drop2.beat_index] == 1, (
        f"Drop 2 at beat_index {drop2.beat_index} has beat_number "
        f"{beat_grid.beat_numbers[drop2.beat_index]}, expected 1"
    )


def test_confidence_is_normalized(synthetic_audio, beat_grid):
    drop1, drop2, novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert 0 < drop1.confidence <= 1.0
    if drop2:
        assert 0 < drop2.confidence <= 1.0


def test_detect_drops_finds_drop1_within_2s(synthetic_audio, beat_grid):
    drop1, _, _novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert abs(drop1.time - AUTOCUE_DROP1_TIME) < 2.0


def test_detect_drops_finds_drop2_within_2s(synthetic_audio, beat_grid):
    _, drop2, _novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert drop2 is not None
    assert abs(drop2.time - AUTOCUE_DROP2_TIME) < 2.0


def test_detect_drops_drop2_after_drop1(synthetic_audio, beat_grid):
    drop1, drop2, novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    assert drop2 is not None
    assert drop2.time > drop1.time


def test_detect_breakdown_returns_candidate(synthetic_audio, beat_grid):
    drop1, drop2, novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    breakdown = detect_breakdown(synthetic_audio, beat_grid, novelty, drop1, drop2)
    assert breakdown is not None
    assert isinstance(breakdown, DropCandidate)


def test_detect_breakdown_is_between_drops(synthetic_audio, beat_grid):
    drop1, drop2, novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    breakdown = detect_breakdown(synthetic_audio, beat_grid, novelty, drop1, drop2)
    assert drop1.time < breakdown.time < drop2.time


def test_breakdown_lands_on_bar_one(synthetic_audio, beat_grid):
    drop1, drop2, novelty = detect_drops(synthetic_audio, beat_grid, sensitivity="medium")
    breakdown = detect_breakdown(synthetic_audio, beat_grid, novelty, drop1, drop2)
    assert beat_grid.beat_numbers[breakdown.beat_index] == 1, (
        f"Breakdown at beat_index {breakdown.beat_index} has beat_number "
        f"{beat_grid.beat_numbers[breakdown.beat_index]}, expected 1"
    )
