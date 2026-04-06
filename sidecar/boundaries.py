from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import sys

import numpy as np
import librosa
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
import torch
from transformers import DetrForObjectDetection, DetrImageProcessor
from PIL import Image
import scipy.signal

from beatgrid import BeatGrid, bar_one_indices


@dataclass
class BoundaryCandidate:
    beat_index: int        # index into beat_grid.beat_times
    time: float            # beat_grid.beat_times[beat_index]
    detr_confidence: float # 0.0 for fallback-generated candidates


def snap_to_four_bar(
    timestamps: list[float],
    confidences: list[float],
    beat_grid: BeatGrid,
) -> list[BoundaryCandidate]:
    """Snap raw timestamps to nearest 4-bar boundary, dedup, sort ascending."""
    if not timestamps:
        return []

    bar_ones = bar_one_indices(beat_grid)
    four_bar = bar_ones[::4]  # every 4th bar-1 = every 16 beats
    four_bar_times = beat_grid.beat_times[four_bar]

    # Snap each timestamp to nearest 4-bar boundary
    best: dict[int, float] = {}  # beat_index -> best confidence
    for ts, conf in zip(timestamps, confidences):
        nearest_idx = int(np.argmin(np.abs(four_bar_times - ts)))
        beat_idx = int(four_bar[nearest_idx])
        if beat_idx not in best or conf > best[beat_idx]:
            best[beat_idx] = conf

    candidates = [
        BoundaryCandidate(
            beat_index=bi,
            time=float(beat_grid.beat_times[bi]),
            detr_confidence=conf,
        )
        for bi, conf in best.items()
    ]
    return sorted(candidates, key=lambda c: c.beat_index)


_SR = 22050
_N_FFT = 2048
_N_MELS = 128


def audio_to_spectrogram_image(audio_path: Path) -> tuple[np.ndarray, int]:
    """Load audio and convert to RGB mel spectrogram image.

    Returns (image, n_frames) where image is uint8 RGB shape (n_mels, n_frames, 3).
    """
    y, sr = librosa.load(str(audio_path), sr=_SR, mono=True)
    S = librosa.feature.melspectrogram(y=y, sr=_SR, n_fft=_N_FFT, n_mels=_N_MELS)
    S_db = librosa.power_to_db(S, ref=np.max)

    # Normalize to [0, 1] for colormap
    mapper = ScalarMappable(norm=Normalize(vmin=S_db.min(), vmax=S_db.max()), cmap="viridis")
    rgba = mapper.to_rgba(S_db, bytes=True)  # shape (n_mels, n_frames, 4) uint8
    rgb = rgba[:, :, :3]  # drop alpha

    return rgb, S_db.shape[1]


_MODEL_ID = "disco-eth/cue-detr"

# Module-level cache — loaded once per session
_model: DetrForObjectDetection | None = None
_processor: DetrImageProcessor | None = None


def _get_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def is_model_cached() -> bool:
    """Check if the CUE-DETR model is already downloaded in the HF cache."""
    from huggingface_hub import try_to_load_from_cache
    result = try_to_load_from_cache(_MODEL_ID, "config.json")
    return isinstance(result, str)


def download_model(progress_callback=None) -> None:
    """Download the CUE-DETR model to the HF cache with progress reporting.

    progress_callback(downloaded_bytes, total_bytes) is called during download.
    """
    from huggingface_hub import snapshot_download
    from huggingface_hub.utils import tqdm as hf_tqdm

    if is_model_cached():
        if progress_callback:
            progress_callback(1, 1)
        return

    snapshot_download(
        _MODEL_ID,
        tqdm_class=_make_progress_tqdm(progress_callback) if progress_callback else None,
    )


def _make_progress_tqdm(callback):
    """Create a tqdm-compatible class that forwards progress to a callback."""
    from tqdm import tqdm as _tqdm

    class _ProgressTqdm(_tqdm):
        def update(self, n=1):
            super().update(n)
            if callback and self.total:
                callback(self.n, self.total)

    return _ProgressTqdm


def _load_model() -> tuple[DetrForObjectDetection, DetrImageProcessor]:
    global _model, _processor
    if _model is None:
        device = _get_device()
        print(f"[boundaries] Loading CUE-DETR model on {device}...", file=sys.stderr)
        _processor = DetrImageProcessor.from_pretrained(_MODEL_ID)
        _model = DetrForObjectDetection.from_pretrained(_MODEL_ID)
        _model.to(device)
        _model.eval()
        print("[boundaries] CUE-DETR model loaded.", file=sys.stderr)
    return _model, _processor


# CUE-DETR sliding window parameters (from reference implementation)
_W_WIN = 355
_OVERLAP = 0.75
_PADDING = 266

# Sensitivity name -> find_peaks height threshold
_SENSITIVITY_HEIGHT: dict[str, float] = {
    "low": 0.7,
    "medium": 0.5,
    "high": 0.3,
}


def _run_detr_inference(
    spectrogram_image: np.ndarray,
    n_frames: int,
    sensitivity: str,
    bpm: float,
) -> list[tuple[float, float]]:
    """Run DETR sliding window on spectrogram image.

    Returns list of (timestamp_seconds, confidence) tuples.
    """
    if sensitivity not in _SENSITIVITY_HEIGHT:
        raise ValueError(
            f"Invalid sensitivity '{sensitivity}', must be one of: "
            f"{', '.join(_SENSITIVITY_HEIGHT)}"
        )

    model, processor = _load_model()
    device = next(model.parameters()).device
    height = _SENSITIVITY_HEIGHT[sensitivity]

    h, w = spectrogram_image.shape[:2]
    stride = int(_W_WIN * (1 - _OVERLAP))

    # Pad spectrogram horizontally only (time axis)
    padded = np.pad(
        spectrogram_image,
        ((0, 0), (_PADDING, _PADDING), (0, 0)),
        mode="edge",
    )
    padded_w = padded.shape[1]

    # Collect per-pixel scores across all windows
    scores = np.zeros(padded_w, dtype=np.float64)
    counts = np.zeros(padded_w, dtype=np.float64)

    for start in range(0, padded_w - _W_WIN + 1, stride):
        window = padded[:, start:start + _W_WIN, :]
        pil_img = Image.fromarray(window)

        inputs = processor(images=pil_img, return_tensors="pt")
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = model(**inputs)

        target_sizes = torch.tensor([[window.shape[0], window.shape[1]]], device=device)
        results = processor.post_process_object_detection(
            outputs, target_sizes=target_sizes, threshold=0.1
        )[0]

        boxes = results["boxes"].cpu().numpy()   # (N, 4) x0,y0,x1,y1
        confs = results["scores"].cpu().numpy()  # (N,)

        for box, conf in zip(boxes, confs):
            center_x = int((box[0] + box[2]) / 2)
            global_x = start + center_x
            if 0 <= global_x < padded_w:
                scores[global_x] += conf
                counts[global_x] += 1

    # Average overlapping window scores and trim padding
    nonzero = counts > 0
    scores[nonzero] /= counts[nonzero]
    scores = scores[_PADDING:_PADDING + w]

    # Normalize to [0, 1]
    max_score = scores.max()
    if max_score > 0:
        scores /= max_score

    # Peak picking with BPM-aware minimum distance
    # hop_length = n_fft // 4 = 512 (librosa default used in melspectrogram)
    hop_length = _N_FFT // 4
    # 1 bar at given BPM in spectrogram frames
    bar_frames = (4 * 60.0 / max(bpm, 60.0)) * _SR / hop_length
    min_distance = max(int(4 * bar_frames), 1)  # 4 bars minimum separation

    peaks, properties = scipy.signal.find_peaks(
        scores, height=height, distance=min_distance
    )

    # Convert pixel positions (= spectrogram frames) to timestamps
    timestamps = librosa.frames_to_time(peaks, sr=_SR, hop_length=hop_length)
    peak_scores = properties["peak_heights"]

    return list(zip(timestamps.tolist(), peak_scores.tolist()))


def get_phrase_boundaries(
    audio_path: Path,
    beat_grid: BeatGrid,
    sensitivity: str = "medium",
) -> list[BoundaryCandidate]:
    """Find phrase boundaries using CUE-DETR, snapped to 4-bar boundaries.

    Returns BoundaryCandidates sorted by beat_index ascending.
    """
    spectrogram, n_frames = audio_to_spectrogram_image(audio_path)

    raw_boundaries = _run_detr_inference(
        spectrogram, n_frames, sensitivity, beat_grid.bpm
    )

    timestamps = [ts for ts, _ in raw_boundaries]
    confidences = [conf for _, conf in raw_boundaries]

    return snap_to_four_bar(timestamps, confidences, beat_grid)


def snap_to_bar_one(timestamp: float, beat_grid: BeatGrid) -> int:
    """Snap a single timestamp to the nearest bar-1 beat. Returns beat index."""
    bar_ones = bar_one_indices(beat_grid)
    bar_one_times = beat_grid.beat_times[bar_ones]
    nearest_idx = int(np.argmin(np.abs(bar_one_times - timestamp)))
    return int(bar_ones[nearest_idx])
