import pytest
from unittest.mock import patch, MagicMock, call
from pathlib import Path

from rekordbox_writer import is_rekordbox_running, write_hot_cues
from cues import CuePoint


def test_is_rekordbox_running_false():
    with patch("rekordbox_writer.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1)
        assert is_rekordbox_running() is False


def test_is_rekordbox_running_true():
    with patch("rekordbox_writer.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        assert is_rekordbox_running() is True


def test_write_hot_cues_refuses_when_rekordbox_running():
    cues = [CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start")]
    with patch("rekordbox_writer.is_rekordbox_running", return_value=True):
        with pytest.raises(RuntimeError, match="Rekordbox is currently running"):
            write_hot_cues(Path("/fake/track.mp3"), cues)


def test_write_hot_cues_raises_on_unknown_color():
    cues = [CuePoint(number=1, color="purple", time=0.0, beat_index=0, label="Start")]
    with patch("rekordbox_writer.is_rekordbox_running", return_value=False):
        with pytest.raises(ValueError, match="Unknown cue color"):
            write_hot_cues(Path("/fake/track.mp3"), cues)


def test_write_hot_cues_raises_when_track_not_found():
    cues = [CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start")]
    mock_db = MagicMock()
    mock_db.get_content.return_value = []

    with patch("rekordbox_writer.is_rekordbox_running", return_value=False), \
         patch("rekordbox_writer.Rekordbox6Database", return_value=mock_db):
        with pytest.raises(ValueError, match="Track not found"):
            write_hot_cues(Path("/fake/track.mp3"), cues)


def _make_db_with_track(content_id: str, folder_path: str):
    mock_content = MagicMock()
    mock_content.FolderPath = folder_path
    mock_content.ID = content_id

    mock_db = MagicMock()
    mock_db.get_content.return_value = [mock_content]
    return mock_db, mock_content


def test_write_hot_cues_deletes_existing_cues():
    cues = [CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start")]
    mock_db, _ = _make_db_with_track("track-1", "/fake/track.mp3")

    existing_row_a = MagicMock()
    existing_row_b = MagicMock()
    mock_db.get_cue.return_value = [existing_row_a, existing_row_b]

    with patch("rekordbox_writer.is_rekordbox_running", return_value=False), \
         patch("rekordbox_writer.Rekordbox6Database", return_value=mock_db), \
         patch("rekordbox_writer.DjmdCue"):
        write_hot_cues(Path("/fake/track.mp3"), cues)

    mock_db.session.delete.assert_has_calls(
        [call(existing_row_a), call(existing_row_b)], any_order=False
    )


def test_write_hot_cues_handles_no_existing_cues():
    cues = [CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start")]
    mock_db, _ = _make_db_with_track("track-1", "/fake/track.mp3")
    mock_db.get_cue.return_value = []

    with patch("rekordbox_writer.is_rekordbox_running", return_value=False), \
         patch("rekordbox_writer.Rekordbox6Database", return_value=mock_db), \
         patch("rekordbox_writer.DjmdCue"):
        write_hot_cues(Path("/fake/track.mp3"), cues)

    mock_db.session.delete.assert_not_called()


def test_write_hot_cues_inserts_correct_orm_rows():
    cues = [
        CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start"),
        CuePoint(number=2, color="yellow", time=14.2, beat_index=32, label="32"),
    ]
    mock_db, _ = _make_db_with_track("track-abc", "/fake/track.mp3")
    mock_db.get_cue.return_value = []

    with patch("rekordbox_writer.is_rekordbox_running", return_value=False), \
         patch("rekordbox_writer.Rekordbox6Database", return_value=mock_db), \
         patch("rekordbox_writer.DjmdCue") as MockDjmdCue, \
         patch("rekordbox_writer.uuid4", side_effect=["uuid-1", "uuid-2"]):
        write_hot_cues(Path("/fake/track.mp3"), cues)

    assert MockDjmdCue.call_count == 2
    assert mock_db.session.add.call_count == 2
    mock_db.commit.assert_called_once()

    first_kwargs = MockDjmdCue.call_args_list[0][1]
    assert first_kwargs["ID"] == "uuid-1"
    assert first_kwargs["ContentID"] == "track-abc"
    assert first_kwargs["InMsec"] == 0
    assert first_kwargs["Kind"] == 1
    assert first_kwargs["Comment"] == "Start"
    assert first_kwargs["Color"] == 5  # green = ID 5 in djmdColor
    assert first_kwargs["ColorTableIndex"] == 0

    second_kwargs = MockDjmdCue.call_args_list[1][1]
    assert second_kwargs["ID"] == "uuid-2"
    assert second_kwargs["InMsec"] == 14200
    assert second_kwargs["Kind"] == 2
    assert second_kwargs["Comment"] == "32"


def test_write_hot_cues_queries_cue_by_content_id():
    cues = [CuePoint(number=1, color="green", time=0.0, beat_index=0, label="Start")]
    mock_db, _ = _make_db_with_track("track-xyz", "/fake/track.mp3")
    mock_db.get_cue.return_value = []

    with patch("rekordbox_writer.is_rekordbox_running", return_value=False), \
         patch("rekordbox_writer.Rekordbox6Database", return_value=mock_db), \
         patch("rekordbox_writer.DjmdCue"):
        write_hot_cues(Path("/fake/track.mp3"), cues)

    mock_db.get_cue.assert_called_once_with(ContentID="track-xyz")
