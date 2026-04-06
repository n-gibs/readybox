import numpy as np
import pytest
from beatgrid import BeatGrid
from cues import CuePoint, calculate_cue_points, nearest_beat_index, beat_at_offset
from drops import DropCandidate

BPM = 128.0
DURATION = 180.0


@pytest.fixture
def simple_grid() -> BeatGrid:
    beat_interval = 60.0 / BPM
    beat_times = np.arange(0.0, DURATION, beat_interval)
    beat_numbers = np.tile(np.array([1, 2, 3, 4], dtype=np.int8), len(beat_times) // 4 + 1)[:len(beat_times)]
    return BeatGrid(beat_times=beat_times, bpm=BPM, beat_numbers=beat_numbers)


def drop_at(beat_idx: int, grid: BeatGrid) -> DropCandidate:
    return DropCandidate(
        time=float(grid.beat_times[beat_idx]),
        beat_index=beat_idx,
        confidence=0.9,
    )


def test_nearest_beat_index_exact(simple_grid):
    t = float(simple_grid.beat_times[10])
    assert nearest_beat_index(t, simple_grid) == 10


def test_nearest_beat_index_between_beats(simple_grid):
    t = (simple_grid.beat_times[10] + simple_grid.beat_times[11]) / 2
    result = nearest_beat_index(t, simple_grid)
    assert result in (10, 11)


def test_beat_at_offset_positive(simple_grid):
    assert beat_at_offset(start_beat=10, offset=32, beat_grid=simple_grid) == 42


def test_beat_at_offset_negative(simple_grid):
    assert beat_at_offset(start_beat=100, offset=-64, beat_grid=simple_grid) == 36


def test_beat_at_offset_clamps_to_zero(simple_grid):
    assert beat_at_offset(start_beat=10, offset=-100, beat_grid=simple_grid) == 0


def test_calculate_cue_points_count_with_two_drops(simple_grid):
    drop1 = drop_at(100, simple_grid)
    drop2 = drop_at(200, simple_grid)
    breakdown = drop_at(150, simple_grid)
    cues = calculate_cue_points(drop1, drop2, breakdown, simple_grid)
    assert len(cues) == 7


def test_calculate_cue_points_count_with_one_drop(simple_grid):
    drop1 = drop_at(100, simple_grid)
    breakdown = drop_at(150, simple_grid)
    cues = calculate_cue_points(drop1, None, breakdown, simple_grid)
    assert len(cues) == 5


def test_calculate_cue_points_colors(simple_grid):
    drop1 = drop_at(100, simple_grid)
    drop2 = drop_at(200, simple_grid)
    breakdown = drop_at(150, simple_grid)
    cues = calculate_cue_points(drop1, drop2, breakdown, simple_grid)
    colors = [c.color for c in cues]
    assert colors == ["green", "yellow", "orange", "red", "blue", "orange", "red"]


def test_calculate_cue_points_green_is_beat_zero(simple_grid):
    drop1 = drop_at(100, simple_grid)
    drop2 = drop_at(200, simple_grid)
    breakdown = drop_at(150, simple_grid)
    cues = calculate_cue_points(drop1, drop2, breakdown, simple_grid)
    green = next(c for c in cues if c.color == "green")
    assert abs(green.time - simple_grid.beat_times[0]) < 0.01


def test_calculate_cue_points_orange1_is_64_before_drop1(simple_grid):
    drop1 = drop_at(100, simple_grid)
    drop2 = drop_at(200, simple_grid)
    breakdown = drop_at(150, simple_grid)
    cues = calculate_cue_points(drop1, drop2, breakdown, simple_grid)
    oranges = [c for c in cues if c.color == "orange"]
    assert oranges[0].beat_index == 36  # 100 - 64
