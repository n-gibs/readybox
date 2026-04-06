# tests/test_tags.py
import pytest
from tags import extract_artist_from_filename, get_artist, set_tags


# --- extract_artist_from_filename ---

def test_extract_artist_with_hyphen():
    assert extract_artist_from_filename('Calvin Harris - One Kiss.mp3') == 'Calvin Harris'

def test_extract_artist_strips_whitespace():
    assert extract_artist_from_filename('  Avicii  - Levels.mp3') == 'Avicii'

def test_extract_artist_no_hyphen_returns_empty():
    assert extract_artist_from_filename('OnlyTrackName.mp3') == ''

def test_extract_artist_uses_first_hyphen():
    assert extract_artist_from_filename('Artist - Feat. B - Track.mp3') == 'Artist'


# --- get_artist ---

def test_get_artist_returns_empty_when_tag_missing(tmp_mp3):
    assert get_artist(tmp_mp3) == ''

def test_get_artist_returns_value_when_set(tmp_mp3_with_artist):
    assert get_artist(tmp_mp3_with_artist) == 'Calvin Harris'


# --- set_tags ---

def test_set_tags_writes_artist_to_mp3(tmp_mp3):
    from mutagen.easyid3 import EasyID3
    set_tags(tmp_mp3, 'House', 'Calvin Harris')
    audio = EasyID3(tmp_mp3)
    assert audio['artist'][0] == 'Calvin Harris'

def test_set_tags_writes_genre_to_mp3(tmp_mp3):
    from mutagen.easyid3 import EasyID3
    set_tags(tmp_mp3, 'House', 'Calvin Harris')
    audio = EasyID3(tmp_mp3)
    assert audio['genre'][0] == 'House'

def test_set_tags_overwrites_existing_artist(tmp_mp3_with_artist):
    from mutagen.easyid3 import EasyID3
    set_tags(tmp_mp3_with_artist, 'Trap', 'New Artist')
    audio = EasyID3(tmp_mp3_with_artist)
    assert audio['artist'][0] == 'New Artist'


# --- WAV support ---

def test_get_artist_returns_empty_for_wav_without_tag(tmp_wav):
    assert get_artist(tmp_wav) == ''

def test_set_tags_writes_genre_and_artist_to_wav(tmp_wav):
    from mutagen.wave import WAVE
    set_tags(tmp_wav, 'Techno', 'Aphex Twin')
    audio = WAVE(tmp_wav)
    assert audio.tags is not None
    assert str(audio.tags.getall('TPE1')[0]) == 'Aphex Twin'
    assert str(audio.tags.getall('TCON')[0]) == 'Techno'
