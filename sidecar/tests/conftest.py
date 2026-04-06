import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

@pytest.fixture
def tmp_mp3(tmp_path):
    """Minimal MP3 file with empty ID3 tags — writable by mutagen."""
    from mutagen.easyid3 import EasyID3
    path = str(tmp_path / 'test - track.mp3')
    EasyID3().save(path)
    return path


@pytest.fixture
def tmp_mp3_with_artist(tmp_path):
    """MP3 file with artist tag pre-set."""
    from mutagen.easyid3 import EasyID3
    path = str(tmp_path / 'Calvin Harris - One Kiss.mp3')
    audio = EasyID3()
    audio['artist'] = ['Calvin Harris']
    audio.save(path)
    return path


@pytest.fixture
def tmp_music_dir(tmp_path):
    """Empty directory to act as ~/Music/DJ_Music in tests."""
    d = tmp_path / 'DJ_Music'
    d.mkdir()
    return str(d)


@pytest.fixture
def tmp_wav(tmp_path):
    """Minimal WAV file — writable by mutagen.wave.WAVE."""
    import wave
    import struct
    path = str(tmp_path / 'test.wav')
    with wave.open(path, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(44100)
        wf.writeframes(struct.pack('<h', 0))
    return path


@pytest.fixture
def tmp_unprocessed_dir(tmp_path):
    """Directory with a few dummy audio files to act as unprocessed_music."""
    d = tmp_path / 'unprocessed'
    d.mkdir()
    # Create minimal MP3 stubs (just need to exist as files)
    from mutagen.easyid3 import EasyID3
    for name in ['Calvin Harris - One Kiss.mp3', 'Avicii - Levels.mp3']:
        p = str(d / name)
        EasyID3().save(p)
    # Non-audio file that should be ignored
    (d / 'cover.jpg').touch()
    return str(d)


import numpy as np
from pathlib import Path
from audio import AudioData
from beatgrid import BeatGrid, bar_one_indices

AUTOCUE_SR = 22050
AUTOCUE_DURATION = 180.0
AUTOCUE_BPM = 128.0
AUTOCUE_DROP1_TIME = 60.0
AUTOCUE_DROP2_TIME = 120.0
AUTOCUE_BREAKDOWN_TIME = 93.75  # bar-1 aligned at beat index 200


@pytest.fixture
def synthetic_audio() -> AudioData:
    """3-minute synthetic track with drops at 60s and 120s, breakdown at 90-105s."""
    n = int(AUTOCUE_SR * AUTOCUE_DURATION)
    t = np.linspace(0, AUTOCUE_DURATION, n)
    y = np.zeros(n, dtype=np.float32)

    # Background: light mid-frequency content
    y += 0.05 * np.sin(2 * np.pi * 440 * t).astype(np.float32)

    # Drop 1 at 60s
    d1 = int(AUTOCUE_DROP1_TIME * AUTOCUE_SR)
    d1_end = int(90 * AUTOCUE_SR)
    y[d1:d1_end] += (0.8 * np.sin(2 * np.pi * 60 * t[d1:d1_end])).astype(np.float32)

    # Breakdown at 90-105s
    bk_start = int(90 * AUTOCUE_SR)
    bk_end = int(105 * AUTOCUE_SR)
    y[bk_start:bk_end] *= 0.05
    y[bk_start:bk_end] += (0.3 * np.sin(2 * np.pi * 800 * t[bk_start:bk_end])).astype(np.float32)

    # Drop 2 at 120s
    d2 = int(AUTOCUE_DROP2_TIME * AUTOCUE_SR)
    d2_end = int(150 * AUTOCUE_SR)
    y[d2:d2_end] += (0.8 * np.sin(2 * np.pi * 60 * t[d2:d2_end])).astype(np.float32)

    return AudioData(y=y, sr=AUTOCUE_SR, duration=AUTOCUE_DURATION, path=Path("synthetic.wav"))


@pytest.fixture
def beat_grid() -> BeatGrid:
    """128 BPM beatgrid starting at t=0 for 3 minutes, with cycling beat numbers."""
    beat_interval = 60.0 / AUTOCUE_BPM
    beat_times = np.arange(0.0, AUTOCUE_DURATION, beat_interval)
    beat_numbers = np.tile(
        np.array([1, 2, 3, 4], dtype=np.int8),
        len(beat_times) // 4 + 1,
    )[:len(beat_times)]
    return BeatGrid(beat_times=beat_times, bpm=AUTOCUE_BPM, beat_numbers=beat_numbers)


from drops import TrackFeatures
from boundaries import BoundaryCandidate


@pytest.fixture
def boundary_candidates_at_drops(beat_grid) -> list[BoundaryCandidate]:
    """BoundaryCandidates at the known drop positions (60s, 120s) and breakdown (90s)."""
    # At 128 BPM, beat_index = time / beat_interval = time * (128/60)
    # 60s -> beat 128, 90s -> beat 192, 120s -> beat 256
    return [
        BoundaryCandidate(beat_index=128, time=60.0, detr_confidence=0.9),
        BoundaryCandidate(beat_index=192, time=90.0, detr_confidence=0.7),
        BoundaryCandidate(beat_index=256, time=120.0, detr_confidence=0.85),
    ]
