# sidecar/files.py
import os
import shutil
from datetime import datetime
from send2trash import send2trash

MUSIC_DIR = os.path.expanduser('~/Music/DJ_Music')
UNPROCESSED_DIR = os.path.expanduser('~/Downloads/unprocessed_music')


def list_songs(directory: str = UNPROCESSED_DIR) -> list:
    """Returns sorted list of audio filenames (not full paths) at root of directory."""
    supported = ('.mp3', '.m4a', '.wav')
    results = []
    for f in os.listdir(directory):
        full = os.path.join(directory, f)
        if os.path.isfile(full) and f.lower().endswith(supported):
            results.append(f)
    return sorted(results)


def organize_file(file_path: str, genre: str, music_dir: str = MUSIC_DIR) -> str:
    """Moves file to music_dir/YYYY_MM_Genre/. Returns destination path."""
    ctime = os.path.getctime(file_path)
    year_month = datetime.fromtimestamp(ctime).strftime('%Y_%m')
    dest_dir = os.path.join(music_dir, f'{year_month}_{genre}')
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, os.path.basename(file_path))
    shutil.move(file_path, dest_path)
    return dest_path


def delete_file(file_path: str) -> None:
    """Moves file to macOS Trash."""
    send2trash(file_path)
