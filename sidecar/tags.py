# sidecar/tags.py
import os
from mutagen.easyid3 import EasyID3
from mutagen.mp4 import MP4
from mutagen.wave import WAVE
from mutagen.id3 import ID3NoHeaderError, TPE1, TCON


def extract_artist_from_filename(filename: str) -> str:
    """Returns text before first '-', stripped. '' if no hyphen."""
    name = os.path.splitext(os.path.basename(filename))[0].strip()
    if '-' in name:
        return name.split('-')[0].strip()
    return ''


def get_artist(file_path: str) -> str:
    """Returns artist tag string, or '' if not set or unreadable."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.mp3':
        try:
            audio = EasyID3(file_path)
            values = audio.get('artist', [])
            return values[0] if values else ''
        except (ID3NoHeaderError, KeyError):
            return ''
    elif ext == '.m4a':
        audio = MP4(file_path)
        if audio.tags is None:
            return ''
        try:
            values = audio.tags.get('\xa9ART', [])
            return values[0] if values else ''
        except (AttributeError, KeyError):
            return ''
    elif ext == '.wav':
        try:
            audio = WAVE(file_path)
            if audio.tags:
                frames = audio.tags.getall('TPE1')
                return str(frames[0]) if frames else ''
        except (AttributeError, KeyError):
            return ''
    return ''


def set_tags(file_path: str, genre: str, artist: str) -> None:
    """Writes both genre and artist in a single save operation."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.mp3':
        try:
            audio = EasyID3(file_path)
        except ID3NoHeaderError:
            audio = EasyID3()
        audio['genre'] = genre
        audio['artist'] = artist
        audio.save(file_path)
    elif ext == '.m4a':
        audio = MP4(file_path)
        audio.tags['\xa9gen'] = [genre]
        audio.tags['\xa9ART'] = [artist]
        audio.save()
    elif ext == '.wav':
        audio = WAVE(file_path)
        if audio.tags is None:
            audio.add_tags()
        audio.tags.add(TPE1(encoding=3, text=artist))
        audio.tags.add(TCON(encoding=3, text=genre))
        audio.save()
    else:
        raise ValueError(f"Unsupported format: {ext!r}")
