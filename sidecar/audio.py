from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import librosa


@dataclass
class AudioData:
    y: np.ndarray   # mono audio time series
    sr: int          # sample rate in Hz
    duration: float  # total duration in seconds
    path: Path


def load_audio(path: Path) -> AudioData:
    """Load an audio file into memory using librosa."""
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    y, sr = librosa.load(str(path), sr=None, mono=True)
    duration = librosa.get_duration(y=y, sr=sr)
    return AudioData(y=y, sr=sr, duration=duration, path=path)
