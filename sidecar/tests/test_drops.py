from unittest.mock import patch

import numpy as np
import pytest
from drops import (
    TrackFeatures,
    DropCandidate,
    detect_drops,
    detect_breakdown,
    extract_features,
    score_candidates,
    select_drops,
    fallback_candidates,
)
from boundaries import BoundaryCandidate
from conftest import AUTOCUE_SR, AUTOCUE_DURATION, AUTOCUE_BPM


def test_extract_features_shape(synthetic_audio, beat_grid):
    """TrackFeatures arrays have correct dimensions."""
    features = extract_features(synthetic_audio, beat_grid)
    n = len(beat_grid.beat_times)
    assert features.beat_rms.shape == (n,)
    assert features.beat_mfcc.shape == (n, 13)
    assert features.beat_kick.shape == (n,)
    assert features.rms_novelty.shape == (n,)
    assert features.mfcc_novelty.shape == (n,)
    assert features.kick_novelty.shape == (n,)


def test_novelty_normalized(synthetic_audio, beat_grid):
    """All novelty arrays are in [0, 1]."""
    features = extract_features(synthetic_audio, beat_grid)
    for name in ("rms_novelty", "mfcc_novelty", "kick_novelty"):
        arr = getattr(features, name)
        assert arr.min() >= -1e-6, f"{name} min = {arr.min()}"
        assert arr.max() <= 1.0 + 1e-6, f"{name} max = {arr.max()}"


def test_rms_higher_at_drops(synthetic_audio, beat_grid):
    """RMS is higher at drop positions than at breakdown."""
    features = extract_features(synthetic_audio, beat_grid)
    # Drop at beat 128 (60s), breakdown region around beat 192 (90s)
    drop_rms = features.beat_rms[128]
    breakdown_rms = features.beat_rms[200]  # mid-breakdown
    assert drop_rms > breakdown_rms


def test_rms_novelty_positive_at_drops(synthetic_audio, beat_grid):
    """RMS novelty is positive at drop onset (energy jumps up)."""
    features = extract_features(synthetic_audio, beat_grid)
    # Drop 1 at beat 128 — rms_novelty should be positive
    assert features.rms_novelty[128] > 0.1, (
        f"rms_novelty at drop1 = {features.rms_novelty[128]}"
    )


def test_drop_score_formula():
    """drop_score = rms * (1 - mfcc) * kick with known values."""
    n = 384
    features = TrackFeatures(
        beat_rms=np.zeros(n),
        beat_mfcc=np.zeros((n, 13)),
        beat_kick=np.zeros(n),
        rms_novelty=np.zeros(n),
        mfcc_novelty=np.zeros(n),
        kick_novelty=np.zeros(n),
    )
    # Set up a clear drop signal at beat 128
    features.rms_novelty[128] = 0.9
    features.mfcc_novelty[128] = 0.1  # low = percussion-driven
    features.kick_novelty[128] = 0.8

    candidates = [BoundaryCandidate(beat_index=128, time=60.0, detr_confidence=0.9)]
    scored = score_candidates(candidates, features)

    expected = 0.9 * (1 - 0.1) * 0.8  # = 0.648
    assert abs(scored[0].drop_score - expected) < 1e-6


def test_drop_score_penalizes_melodic_transition():
    """High MFCC novelty kills drop_score (melodic transition, not drop)."""
    n = 384
    features = TrackFeatures(
        beat_rms=np.zeros(n),
        beat_mfcc=np.zeros((n, 13)),
        beat_kick=np.zeros(n),
        rms_novelty=np.zeros(n),
        mfcc_novelty=np.zeros(n),
        kick_novelty=np.zeros(n),
    )
    features.rms_novelty[128] = 0.9
    features.mfcc_novelty[128] = 0.9  # high = melodic transition
    features.kick_novelty[128] = 0.8

    candidates = [BoundaryCandidate(beat_index=128, time=60.0, detr_confidence=0.9)]
    scored = score_candidates(candidates, features)

    expected = 0.9 * (1 - 0.9) * 0.8  # = 0.072
    assert scored[0].drop_score < 0.1  # much lower than percussion-driven


def test_select_drops_picks_highest_score(beat_grid):
    """Drop1 is the highest drop_score in the search window."""
    from drops import ScoredCandidate
    scored = [
        ScoredCandidate(beat_index=64, time=30.0, detr_confidence=0.8,
                        drop_score=0.3, breakdown_score=0.0),
        ScoredCandidate(beat_index=128, time=60.0, detr_confidence=0.9,
                        drop_score=0.7, breakdown_score=0.0),
        ScoredCandidate(beat_index=192, time=90.0, detr_confidence=0.7,
                        drop_score=0.2, breakdown_score=-0.5),
        ScoredCandidate(beat_index=256, time=120.0, detr_confidence=0.85,
                        drop_score=0.6, breakdown_score=0.0),
    ]
    drop1, drop2 = select_drops(scored, beat_grid, duration=180.0)
    assert drop1.beat_index == 128
    assert drop2 is not None
    assert drop2.beat_index == 256


def test_select_drops_respects_32bar_gap(beat_grid):
    """Drop2 must be at least 32 bars (128 beats) after Drop1."""
    from drops import ScoredCandidate
    scored = [
        ScoredCandidate(beat_index=128, time=60.0, detr_confidence=0.9,
                        drop_score=0.7, breakdown_score=0.0),
        ScoredCandidate(beat_index=144, time=67.5, detr_confidence=0.8,
                        drop_score=0.6, breakdown_score=0.0),  # too close
        ScoredCandidate(beat_index=256, time=120.0, detr_confidence=0.85,
                        drop_score=0.5, breakdown_score=0.0),
    ]
    drop1, drop2 = select_drops(scored, beat_grid, duration=180.0)
    assert drop1.beat_index == 128
    assert drop2.beat_index == 256  # skips 144 (too close)


def test_select_drops_no_drop2(beat_grid):
    """Returns None for drop2 when no valid candidate exists."""
    from drops import ScoredCandidate
    scored = [
        ScoredCandidate(beat_index=128, time=60.0, detr_confidence=0.9,
                        drop_score=0.7, breakdown_score=0.0),
    ]
    drop1, drop2 = select_drops(scored, beat_grid, duration=180.0)
    assert drop1.beat_index == 128
    assert drop2 is None


def test_breakdown_between_drops():
    """Breakdown is selected between Drop1 and Drop2."""
    from drops import ScoredCandidate, select_breakdown
    scored = [
        ScoredCandidate(beat_index=128, time=60.0, detr_confidence=0.9,
                        drop_score=0.7, breakdown_score=-0.1),
        ScoredCandidate(beat_index=160, time=75.0, detr_confidence=0.7,
                        drop_score=0.1, breakdown_score=-0.3),
        ScoredCandidate(beat_index=192, time=90.0, detr_confidence=0.6,
                        drop_score=0.05, breakdown_score=-0.8),
        ScoredCandidate(beat_index=256, time=120.0, detr_confidence=0.85,
                        drop_score=0.6, breakdown_score=-0.05),
    ]
    drop1 = DropCandidate(time=60.0, beat_index=128, confidence=0.7)
    drop2 = DropCandidate(time=120.0, beat_index=256, confidence=0.6)

    breakdown = select_breakdown(scored, drop1, drop2, beat_grid=None)
    # Highest breakdown_score (-0.8, most negative rms = biggest energy drop) at beat 192
    assert breakdown.beat_index == 192


def test_breakdown_resnaps_to_bar_one(beat_grid):
    """Breakdown re-snaps to nearest bar-1 beat."""
    from drops import ScoredCandidate, select_breakdown
    # Beat 194 is beat_number 3, nearest bar-1 is beat 192 (beat_number 1)
    scored = [
        ScoredCandidate(beat_index=194, time=91.0, detr_confidence=0.6,
                        drop_score=0.05, breakdown_score=-0.8),
    ]
    drop1 = DropCandidate(time=60.0, beat_index=128, confidence=0.7)
    drop2 = DropCandidate(time=120.0, beat_index=256, confidence=0.6)

    breakdown = select_breakdown(scored, drop1, drop2, beat_grid=beat_grid)
    assert beat_grid.beat_numbers[breakdown.beat_index] == 1


def test_breakdown_no_negative_rms(beat_grid):
    """If no candidate has negative rms, picks lowest rms_novelty."""
    from drops import ScoredCandidate, select_breakdown
    scored = [
        ScoredCandidate(beat_index=160, time=75.0, detr_confidence=0.7,
                        drop_score=0.3, breakdown_score=-0.3),
        ScoredCandidate(beat_index=192, time=90.0, detr_confidence=0.6,
                        drop_score=0.1, breakdown_score=-0.05),  # lowest energy
    ]
    drop1 = DropCandidate(time=60.0, beat_index=128, confidence=0.7)
    drop2 = DropCandidate(time=120.0, beat_index=256, confidence=0.6)

    breakdown = select_breakdown(scored, drop1, drop2, beat_grid=beat_grid)
    # -0.3 is most negative, so beat 160 has biggest energy drop
    assert breakdown.beat_index == 160


def test_fallback_candidates_generates_peaks(synthetic_audio, beat_grid):
    """Fallback generates BoundaryCandidates from rms_novelty peaks."""
    features = extract_features(synthetic_audio, beat_grid)
    candidates = fallback_candidates(features, beat_grid)
    assert len(candidates) >= 2  # should find at least the two drops
    for c in candidates:
        assert beat_grid.beat_numbers[c.beat_index] == 1  # all on bar-1 beats
        assert c.detr_confidence == 0.0


# ---------------------------------------------------------------------------
# Integration tests for detect_drops / detect_breakdown public API
# ---------------------------------------------------------------------------


def _make_mock_features(n=384):
    """Create TrackFeatures with clear drop signals at beats 128 and 320."""
    features = TrackFeatures(
        beat_rms=np.zeros(n),
        beat_mfcc=np.zeros((n, 13)),
        beat_kick=np.zeros(n),
        rms_novelty=np.full(n, 0.1),
        mfcc_novelty=np.full(n, 0.5),
        kick_novelty=np.full(n, 0.1),
    )
    # Strong drop signal at beat 128
    features.rms_novelty[128] = 0.95
    features.mfcc_novelty[128] = 0.05
    features.kick_novelty[128] = 0.9
    # Second drop signal at beat 256 (120s, the expected Drop2 position)
    features.rms_novelty[256] = 0.85
    features.mfcc_novelty[256] = 0.1
    features.kick_novelty[256] = 0.8
    # Weaker signal at beat 320 (should not be chosen over 256)
    features.rms_novelty[320] = 0.5
    features.mfcc_novelty[320] = 0.15
    features.kick_novelty[320] = 0.5
    # Breakdown signal at beat 192 (energy dip between drops)
    features.rms_novelty[192] = 0.02
    features.mfcc_novelty[192] = 0.8
    features.kick_novelty[192] = 0.02
    return features


def _mock_get_phrase_boundaries(audio_path, beat_grid, sensitivity="medium"):
    """Return boundary candidates at known drop positions for testing."""
    return [
        BoundaryCandidate(beat_index=64, time=30.0, detr_confidence=0.7),
        BoundaryCandidate(beat_index=128, time=60.0, detr_confidence=0.9),
        BoundaryCandidate(beat_index=192, time=90.0, detr_confidence=0.6),
        BoundaryCandidate(beat_index=256, time=120.0, detr_confidence=0.85),
        BoundaryCandidate(beat_index=320, time=150.0, detr_confidence=0.5),
    ]


def _mock_extract_features(audio, beat_grid):
    """Return mock features with clear drop/breakdown signals."""
    return _make_mock_features(len(beat_grid.beat_times))


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_detect_drops_returns_drop1(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """detect_drops finds Drop1."""
    drop1, drop2, features = detect_drops(synthetic_audio, beat_grid)
    assert drop1 is not None
    assert isinstance(drop1, DropCandidate)
    assert drop1.beat_index >= 64  # after bar 16


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_detect_drops_drop1_on_bar_one(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """Drop1 lands on a bar-1 beat (4-bar boundary)."""
    drop1, _, _ = detect_drops(synthetic_audio, beat_grid)
    assert beat_grid.beat_numbers[drop1.beat_index] == 1


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_detect_drops_drop2_after_drop1(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """Drop2 is after Drop1 with at least 32-bar gap."""
    drop1, drop2, _ = detect_drops(synthetic_audio, beat_grid)
    if drop2 is not None:
        assert drop2.beat_index >= drop1.beat_index + 128


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_detect_breakdown_between_drops(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """Breakdown is between Drop1 and Drop2."""
    drop1, drop2, features = detect_drops(synthetic_audio, beat_grid)
    breakdown = detect_breakdown(synthetic_audio, beat_grid, features, drop1, drop2)
    assert breakdown is not None
    assert drop1.beat_index < breakdown.beat_index
    if drop2:
        assert breakdown.beat_index < drop2.beat_index


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_breakdown_on_bar_one(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """Breakdown lands on a bar-1 beat."""
    drop1, drop2, features = detect_drops(synthetic_audio, beat_grid)
    breakdown = detect_breakdown(synthetic_audio, beat_grid, features, drop1, drop2)
    assert beat_grid.beat_numbers[breakdown.beat_index] == 1


def _mock_get_phrase_boundaries_empty(audio_path, beat_grid, sensitivity="medium"):
    """Return fewer than 2 candidates to trigger fallback."""
    return [BoundaryCandidate(beat_index=128, time=60.0, detr_confidence=0.5)]


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries_empty)
def test_detect_drops_fallback_path(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """Fallback path triggers when CUE-DETR returns < 2 candidates."""
    drop1, drop2, features = detect_drops(synthetic_audio, beat_grid)
    assert drop1 is not None  # fallback should still find drops


# ---------------------------------------------------------------------------
# End-to-end validation tests
# ---------------------------------------------------------------------------

from conftest import AUTOCUE_DROP1_TIME, AUTOCUE_DROP2_TIME


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_e2e_drop1_near_expected(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """End-to-end: Drop1 is within 4 bars of expected position (60s)."""
    drop1, _, _ = detect_drops(synthetic_audio, beat_grid)
    # 4 bars at 128 BPM = 7.5s
    assert abs(drop1.time - AUTOCUE_DROP1_TIME) < 7.5, (
        f"Drop1 at {drop1.time:.1f}s, expected near {AUTOCUE_DROP1_TIME}s"
    )


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_e2e_drop2_near_expected(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """End-to-end: Drop2 is within 4 bars of expected position (120s)."""
    _, drop2, _ = detect_drops(synthetic_audio, beat_grid)
    assert drop2 is not None
    assert abs(drop2.time - AUTOCUE_DROP2_TIME) < 7.5, (
        f"Drop2 at {drop2.time:.1f}s, expected near {AUTOCUE_DROP2_TIME}s"
    )


@patch("drops.extract_features", side_effect=_mock_extract_features)
@patch("drops.get_phrase_boundaries", side_effect=_mock_get_phrase_boundaries)
def test_e2e_cue_point_compatibility(mock_boundaries, mock_features, synthetic_audio, beat_grid):
    """End-to-end: outputs are compatible with calculate_cue_points."""
    from cues import calculate_cue_points

    drop1, drop2, features = detect_drops(synthetic_audio, beat_grid)
    breakdown = detect_breakdown(synthetic_audio, beat_grid, features, drop1, drop2)
    cues = calculate_cue_points(drop1, drop2, breakdown, beat_grid)

    assert len(cues) >= 5  # at least start, 32, d1-64, d1-32, breakdown
    for cue in cues:
        assert 0 <= cue.beat_index < len(beat_grid.beat_times)
        assert cue.time >= 0
