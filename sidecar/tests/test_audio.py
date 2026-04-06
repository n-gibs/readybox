import numpy as np
import pytest
from pathlib import Path
import soundfile as sf
import tempfile
import os

from audio import AudioData, load_audio


def make_wav_file(duration: float = 5.0, sr: int = 22050) -> str:
    n = int(duration * sr)
    y = np.zeros(n, dtype=np.float32)
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, y, sr)
    return tmp.name


def test_load_audio_returns_audio_data():
    path = make_wav_file(duration=5.0, sr=22050)
    try:
        audio = load_audio(Path(path))
        assert isinstance(audio.y, np.ndarray)
        assert audio.sr == 22050
        assert abs(audio.duration - 5.0) < 0.1
        assert audio.path == Path(path)
    finally:
        os.unlink(path)


def test_load_audio_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_audio(Path("/nonexistent/track.mp3"))
