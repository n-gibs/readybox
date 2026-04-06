import numpy as np
import pytest
from drops import (
    TrackFeatures,
    DropCandidate,
    extract_features,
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
