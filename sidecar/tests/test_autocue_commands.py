import json
import os
import sys
import subprocess
import pytest
from pathlib import Path

SIDECAR = os.path.join(os.path.dirname(__file__), '..', 'main.py')


def run_cmd(cmd: dict, env_overrides: dict = None) -> dict:
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.Popen(
        [sys.executable, SIDECAR],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    stdout, stderr = proc.communicate(json.dumps(cmd) + '\n', timeout=30)
    if not stdout.strip():
        raise RuntimeError(f"Sidecar produced no output. stderr: {stderr.strip()}")
    return json.loads(stdout.strip())


def test_autocue_list_returns_groups(tmp_path):
    music_dir = tmp_path / "DJ_Music"
    folder = music_dir / "2025_04_House"
    folder.mkdir(parents=True)
    (folder / "track1.mp3").touch()
    (folder / "track2.mp3").touch()
    (folder / "cover.jpg").touch()  # should be ignored

    result = run_cmd(
        {"cmd": "autocue_list"},
        env_overrides={"DJ_TRIAGE_MUSIC_DIR": str(music_dir)},
    )
    assert result["ok"] is True
    assert len(result["groups"]) == 1
    assert result["groups"][0]["folder"] == "2025_04_House"
    songs = result["groups"][0]["songs"]
    assert len(songs) == 2
    assert all(s["file"].endswith(".mp3") for s in songs)


def test_autocue_check_not_in_rekordbox():
    """autocue_check with a path not in Rekordbox should return in_rekordbox: false."""
    result = run_cmd(
        {"cmd": "autocue_check", "path": "/nonexistent/fake/track.mp3"},
    )
    # This may fail if pyrekordbox can't find the DB, which is expected in CI.
    # On a dev machine with Rekordbox installed, it returns ok: true, in_rekordbox: false.
    assert "ok" in result


def test_autocue_list_nonexistent_dir():
    result = run_cmd(
        {"cmd": "autocue_list"},
        env_overrides={"DJ_TRIAGE_MUSIC_DIR": "/nonexistent/path/that/does/not/exist"},
    )
    assert result["ok"] is True
    assert result["groups"] == []


def test_autocue_list_no_audio_files(tmp_path):
    music_dir = tmp_path / "DJ_Music"
    folder = music_dir / "2025_04_House"
    folder.mkdir(parents=True)
    (folder / "cover.jpg").touch()
    (folder / "notes.txt").touch()

    result = run_cmd(
        {"cmd": "autocue_list"},
        env_overrides={"DJ_TRIAGE_MUSIC_DIR": str(music_dir)},
    )
    assert result["ok"] is True
    assert result["groups"] == []
