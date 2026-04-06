# tests/test_files.py
import os
import pytest
from unittest.mock import patch
from files import list_songs, organize_file, delete_file

MUSIC_DIR_DEFAULT = os.path.expanduser('~/Music/DJ_Music')


# --- list_songs ---

def test_list_songs_returns_audio_files(tmp_unprocessed_dir):
    result = list_songs(tmp_unprocessed_dir)
    assert set(result) == {'Calvin Harris - One Kiss.mp3', 'Avicii - Levels.mp3'}

def test_list_songs_ignores_non_audio(tmp_unprocessed_dir):
    result = list_songs(tmp_unprocessed_dir)
    assert 'cover.jpg' not in result

def test_list_songs_ignores_subfolders(tmp_path):
    (tmp_path / 'House').mkdir()
    (tmp_path / 'House' / 'nested.mp3').touch()
    from mutagen.easyid3 import EasyID3
    root_mp3 = str(tmp_path / 'root.mp3')
    EasyID3().save(root_mp3)
    result = list_songs(str(tmp_path))
    assert result == ['root.mp3']

def test_list_songs_returns_sorted(tmp_unprocessed_dir):
    result = list_songs(tmp_unprocessed_dir)
    assert result == sorted(result)


# --- organize_file ---

def test_organize_file_moves_file(tmp_unprocessed_dir, tmp_music_dir):
    src = os.path.join(tmp_unprocessed_dir, 'Calvin Harris - One Kiss.mp3')
    new_path = organize_file(src, 'House', tmp_music_dir)
    assert os.path.exists(new_path)
    assert not os.path.exists(src)

def test_organize_file_creates_year_month_genre_folder(tmp_unprocessed_dir, tmp_music_dir):
    from datetime import datetime
    src = os.path.join(tmp_unprocessed_dir, 'Calvin Harris - One Kiss.mp3')
    new_path = organize_file(src, 'House', tmp_music_dir)
    year_month = datetime.now().strftime('%Y_%m')
    assert f'{year_month}_House' in new_path

def test_organize_file_preserves_filename(tmp_unprocessed_dir, tmp_music_dir):
    src = os.path.join(tmp_unprocessed_dir, 'Calvin Harris - One Kiss.mp3')
    new_path = organize_file(src, 'House', tmp_music_dir)
    assert os.path.basename(new_path) == 'Calvin Harris - One Kiss.mp3'


# --- delete_file ---

def test_delete_file_calls_send2trash(tmp_unprocessed_dir):
    src = os.path.join(tmp_unprocessed_dir, 'Calvin Harris - One Kiss.mp3')
    with patch('files.send2trash') as mock_trash:
        delete_file(src)
        mock_trash.assert_called_once_with(src)
