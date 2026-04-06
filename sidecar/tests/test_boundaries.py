import numpy as np
import pytest
from beatgrid import BeatGrid
from boundaries import BoundaryCandidate, snap_to_four_bar, snap_to_bar_one


# 128 BPM beatgrid: beat every 0.46875s, bar every 1.875s, 4-bar every 7.5s
BPM = 128.0
BEAT_INTERVAL = 60.0 / BPM
DURATION = 180.0


@pytest.fixture
def beat_grid_128() -> BeatGrid:
    beat_times = np.arange(0.0, DURATION, BEAT_INTERVAL)
    beat_numbers = np.tile(
        np.array([1, 2, 3, 4], dtype=np.int8),
        len(beat_times) // 4 + 1,
    )[:len(beat_times)]
    return BeatGrid(beat_times=beat_times, bpm=BPM, beat_numbers=beat_numbers)


def test_snap_to_four_bar_exact_hit(beat_grid_128):
    """Timestamp exactly on a 4-bar boundary snaps there."""
    # 4-bar boundary at index 0, 16, 32, ... Beat times: 0, 7.5, 15.0, ...
    result = snap_to_four_bar(
        timestamps=[7.5],
        confidences=[0.9],
        beat_grid=beat_grid_128,
    )
    assert len(result) == 1
    assert result[0].beat_index == 16  # 4th bar-1 beat = index 16
    assert result[0].detr_confidence == 0.9


def test_snap_to_four_bar_rounds_to_nearest(beat_grid_128):
    """Timestamp between two 4-bar boundaries snaps to nearest."""
    # 4-bar boundaries at 7.5s (idx 16) and 15.0s (idx 32)
    # Timestamp at 10.0s is closer to 7.5s
    result = snap_to_four_bar(
        timestamps=[10.0],
        confidences=[0.8],
        beat_grid=beat_grid_128,
    )
    assert result[0].beat_index == 16


def test_snap_to_four_bar_deduplicates(beat_grid_128):
    """Two timestamps snapping to same 4-bar boundary keeps highest confidence."""
    result = snap_to_four_bar(
        timestamps=[7.2, 7.8],  # both snap to 7.5s (idx 16)
        confidences=[0.6, 0.9],
        beat_grid=beat_grid_128,
    )
    assert len(result) == 1
    assert result[0].detr_confidence == 0.9


def test_snap_to_four_bar_sorted_by_beat_index(beat_grid_128):
    """Output sorted by beat_index ascending."""
    result = snap_to_four_bar(
        timestamps=[60.0, 30.0, 90.0],
        confidences=[0.8, 0.7, 0.9],
        beat_grid=beat_grid_128,
    )
    indices = [c.beat_index for c in result]
    assert indices == sorted(indices)


def test_snap_to_four_bar_empty_input(beat_grid_128):
    """Empty timestamps returns empty list."""
    result = snap_to_four_bar([], [], beat_grid_128)
    assert result == []


def test_snap_to_bar_one_mid_bar(beat_grid_128):
    """Timestamp mid-bar snaps to nearest bar-1 beat."""
    # Bar-1 beats at 0, 1.875, 3.75, 5.625, 7.5, ...
    # Timestamp at 4.0s is closest to 3.75s (idx 8)
    result = snap_to_bar_one(4.0, beat_grid_128)
    assert beat_grid_128.beat_numbers[result] == 1
    assert result == 8


def test_snap_to_bar_one_exact_hit(beat_grid_128):
    """Timestamp exactly on bar-1 returns that index."""
    result = snap_to_bar_one(7.5, beat_grid_128)
    assert result == 16


# --- Spectrogram image tests ---

from boundaries import audio_to_spectrogram_image


def test_spectrogram_image_shape(tmp_path):
    """Spectrogram image is RGB with correct dimensions."""
    import soundfile as sf

    # Write a 10-second mono wav at 22050 Hz
    sr = 22050
    duration = 10.0
    y = np.random.randn(int(sr * duration)).astype(np.float32) * 0.1
    wav_path = tmp_path / "test.wav"
    sf.write(str(wav_path), y, sr)

    image, n_frames = audio_to_spectrogram_image(wav_path)
    assert image.ndim == 3
    assert image.shape[2] == 3  # RGB
    assert image.shape[0] == 128  # n_mels default
    assert image.shape[1] == n_frames
    assert n_frames > 0


def test_spectrogram_image_values_normalized(tmp_path):
    """Spectrogram image pixel values are in [0, 255] uint8."""
    import soundfile as sf

    sr = 22050
    y = np.random.randn(sr * 5).astype(np.float32) * 0.1
    wav_path = tmp_path / "test.wav"
    sf.write(str(wav_path), y, sr)

    image, _ = audio_to_spectrogram_image(wav_path)
    assert image.dtype == np.uint8
    assert image.min() >= 0
    assert image.max() <= 255
