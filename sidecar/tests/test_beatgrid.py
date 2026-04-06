import numpy as np
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from beatgrid import BeatGrid, TrackNotFoundError, load_beatgrid, check_rekordbox, bar_one_indices


def _make_mock_beat(time_ms: int, bpm_hundredths: int) -> MagicMock:
    beat = MagicMock()
    beat.time = time_ms
    beat.bpm = bpm_hundredths
    return beat


def test_load_beatgrid_returns_beat_grid():
    mock_beat_times_ms = [0, 469, 938, 1406]
    mock_beats = [_make_mock_beat(t, 12800) for t in mock_beat_times_ms]

    mock_pqtz = MagicMock()
    mock_pqtz.beats = mock_beats

    mock_anlz = MagicMock()
    mock_anlz.__getitem__ = MagicMock(return_value=mock_pqtz)

    mock_content = MagicMock()
    mock_content.FolderPath = "/music/track.mp3"
    mock_content.AnalysePath = "AB/ABCDEF12.DAT"

    mock_db = MagicMock()
    mock_db.get_content.return_value = [mock_content]

    with patch("beatgrid.Rekordbox6Database", return_value=mock_db), \
         patch("beatgrid.AnlzFile") as mock_anlz_cls:
        mock_anlz_cls.parse_file.return_value = mock_anlz

        grid = load_beatgrid(
            track_path=Path("/music/track.mp3"),
            db_path=Path("/fake/rekordbox"),
        )

    assert isinstance(grid, BeatGrid)
    assert abs(grid.bpm - 128.0) < 0.1
    assert len(grid.beat_times) == 4
    assert abs(grid.beat_times[0] - 0.0) < 0.01
    assert abs(grid.beat_times[1] - 0.469) < 0.01


def test_load_beatgrid_track_not_found_raises():
    mock_db = MagicMock()
    mock_db.get_content.return_value = []

    with patch("beatgrid.Rekordbox6Database", return_value=mock_db):
        with pytest.raises(TrackNotFoundError):
            load_beatgrid(
                track_path=Path("/music/missing.mp3"),
                db_path=Path("/fake/rekordbox"),
            )


def test_check_rekordbox_found():
    mock_content = MagicMock()
    mock_content.FolderPath = "/music/track.mp3"

    mock_db = MagicMock()
    mock_db.get_content.return_value = [mock_content]

    with patch("beatgrid.Rekordbox6Database", return_value=mock_db):
        result = check_rekordbox(
            track_path=Path("/music/track.mp3"),
            db_path=Path("/fake/rekordbox"),
        )
    assert result is True


def test_check_rekordbox_not_found():
    mock_db = MagicMock()
    mock_db.get_content.return_value = []

    with patch("beatgrid.Rekordbox6Database", return_value=mock_db):
        result = check_rekordbox(
            track_path=Path("/music/missing.mp3"),
            db_path=Path("/fake/rekordbox"),
        )
    assert result is False


def test_bar_one_indices_returns_every_4th():
    """bar_one_indices returns indices where beat_number == 1."""
    beat_times = np.arange(0.0, 8 * 0.46875, 0.46875)  # 8 beats at 128 BPM
    beat_numbers = np.array([1, 2, 3, 4, 1, 2, 3, 4], dtype=np.int8)
    grid = BeatGrid(beat_times=beat_times, bpm=128.0, beat_numbers=beat_numbers)

    result = bar_one_indices(grid)

    np.testing.assert_array_equal(result, [0, 4])


def test_bar_one_indices_fallback_on_empty():
    """When beat_numbers is all-zero, synthesize [1,2,3,4] cycling."""
    beat_times = np.arange(0.0, 12 * 0.46875, 0.46875)  # 12 beats
    beat_numbers = np.zeros(12, dtype=np.int8)
    grid = BeatGrid(beat_times=beat_times, bpm=128.0, beat_numbers=beat_numbers)

    result = bar_one_indices(grid)

    np.testing.assert_array_equal(result, [0, 4, 8])
