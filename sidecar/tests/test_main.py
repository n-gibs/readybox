# tests/test_main.py
import json
import os
import sys
import subprocess
import pytest

SIDECAR = os.path.join(os.path.dirname(__file__), '..', 'main.py')


def run_cmd(cmd: dict) -> dict:
    """Sends one JSON command to main.py via subprocess, returns parsed response."""
    proc = subprocess.Popen(
        [sys.executable, SIDECAR],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    stdout, _ = proc.communicate(json.dumps(cmd) + '\n', timeout=10)
    return json.loads(stdout.strip())


def test_unknown_command_returns_error():
    result = run_cmd({'cmd': 'bogus'})
    assert result['ok'] is False
    assert 'error' in result

def test_list_songs_returns_ok_and_songs_key(tmp_path, monkeypatch):
    # Override UNPROCESSED_DIR in main.py by patching env
    from mutagen.easyid3 import EasyID3
    mp3 = str(tmp_path / 'test.mp3')
    EasyID3().save(mp3)
    # Patch via env var — we'll add support for this in main.py
    env = os.environ.copy()
    env['DJ_TRIAGE_UNPROCESSED_DIR'] = str(tmp_path)
    proc = subprocess.Popen(
        [sys.executable, SIDECAR],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=env,
    )
    stdout, _ = proc.communicate(json.dumps({'cmd': 'list_songs'}) + '\n', timeout=10)
    result = json.loads(stdout.strip())
    assert result['ok'] is True
    assert 'songs' in result
    assert 'test.mp3' in result['songs']

def test_get_artist_missing_tag_returns_empty_and_suggested(tmp_path, monkeypatch):
    from mutagen.easyid3 import EasyID3
    mp3 = str(tmp_path / 'Calvin Harris - One Kiss.mp3')
    EasyID3().save(mp3)
    env = os.environ.copy()
    env['DJ_TRIAGE_UNPROCESSED_DIR'] = str(tmp_path)
    proc = subprocess.Popen(
        [sys.executable, SIDECAR],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=env,
    )
    stdout, _ = proc.communicate(
        json.dumps({'cmd': 'get_artist', 'file': 'Calvin Harris - One Kiss.mp3'}) + '\n',
        timeout=10,
    )
    result = json.loads(stdout.strip())
    assert result['ok'] is True
    assert result['artist'] == ''
    assert result['suggested'] == 'Calvin Harris'

def test_malformed_json_returns_error():
    proc = subprocess.Popen(
        [sys.executable, SIDECAR],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True,
    )
    stdout, _ = proc.communicate('not json\n', timeout=10)
    result = json.loads(stdout.strip())
    assert result['ok'] is False
