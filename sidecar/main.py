# sidecar/main.py
import sys
import json
import os

# Allow test overriding via environment variable
UNPROCESSED_DIR = os.environ.get(
    'DJ_TRIAGE_UNPROCESSED_DIR',
    os.path.expanduser('~/Downloads/unprocessed_music')
)

MUSIC_DIR = os.environ.get(
    'DJ_TRIAGE_MUSIC_DIR',
    os.path.expanduser('~/Music/DJ_Music')
)


def handle(cmd: dict) -> dict:
    action = cmd.get('cmd')

    if action == 'list_songs':
        from files import list_songs
        songs = list_songs(UNPROCESSED_DIR)
        return {'ok': True, 'songs': songs, 'directory': UNPROCESSED_DIR}

    elif action == 'get_artist':
        from tags import get_artist, extract_artist_from_filename
        file_path = os.path.join(UNPROCESSED_DIR, cmd['file'])
        artist = get_artist(file_path)
        suggested = extract_artist_from_filename(cmd['file']) if not artist else ''
        return {'ok': True, 'artist': artist, 'suggested': suggested}

    elif action == 'organize':
        from tags import set_tags
        from files import organize_file
        file_path = os.path.join(UNPROCESSED_DIR, cmd['file'])
        set_tags(file_path, cmd['genre'], cmd['artist'])
        new_path = organize_file(file_path, cmd['genre'])
        return {'ok': True, 'new_path': new_path}

    elif action == 'delete':
        from files import delete_file
        file_path = os.path.join(UNPROCESSED_DIR, cmd['file'])
        delete_file(file_path)
        return {'ok': True}

    elif action == 'autocue_list':
        return _autocue_list()

    elif action == 'autocue_check':
        return _autocue_check(cmd['path'])

    elif action == 'autocue_load':
        return _autocue_load(cmd['path'])

    elif action == 'autocue_analyze':
        return _autocue_analyze(cmd['path'], cmd.get('sensitivity', 'medium'))

    elif action == 'autocue_save':
        return _autocue_save(cmd['path'], cmd['cue_points'])

    elif action == 'model_status':
        return _model_status()

    else:
        return {'ok': False, 'error': f'Unknown command: {action}'}


def _autocue_list() -> dict:
    """List songs from MUSIC_DIR grouped by subfolder."""
    from pathlib import Path
    from beatgrid import open_db, get_rekordbox_paths

    music_path = Path(MUSIC_DIR)
    if not music_path.exists():
        return {'ok': True, 'groups': []}

    try:
        rb_paths = get_rekordbox_paths(open_db())
    except Exception as e:
        rb_paths = set()

    supported = ('.mp3', '.m4a', '.wav', '.aiff', '.flac')
    groups = []

    for folder in sorted(music_path.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not folder.is_dir():
            continue
        songs = []
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix.lower() in supported:
                try:
                    in_rb = str(f) in rb_paths
                except Exception:
                    in_rb = False
                songs.append({
                    'file': f.name,
                    'path': str(f),
                    'in_rekordbox': in_rb,
                    'has_cues': False,
                })
        if songs:
            groups.append({'folder': folder.name, 'songs': songs})

    return {'ok': True, 'groups': groups}


def _autocue_check(path: str) -> dict:
    """Check if a track exists in the Rekordbox database."""
    from pathlib import Path
    from beatgrid import check_rekordbox

    try:
        in_rb = check_rekordbox(Path(path))
        return {'ok': True, 'in_rekordbox': in_rb, 'bpm': 0.0}
    except Exception as e:
        return {'ok': False, 'error': str(e)}


def _color_from_index(index: int) -> str:
    """Map a Rekordbox ColorTableIndex to a color name."""
    if index <= 25:
        return 'green'
    if index <= 31:
        return 'yellow'
    if index <= 38:
        return 'orange'
    return 'red'


def _autocue_load(path: str) -> dict:
    """Load beat grid and existing Rekordbox cue points without running drop detection."""
    from pathlib import Path
    from audio import load_audio
    from beatgrid import open_db, _find_content, load_beatgrid

    track_path = Path(path)
    try:
        audio = load_audio(track_path)
        beat_grid = load_beatgrid(track_path)
    except Exception as e:
        return {'ok': False, 'error': str(e)}

    db = open_db()
    content = _find_content(db, track_path)
    existing_cues = []
    if content is not None:
        raw_cues = [c for c in db.get_cue() if c.ContentID == content.ID]
        raw_cues.sort(key=lambda c: c.Kind)
        for c in raw_cues:
            existing_cues.append({
                'number': int(c.Kind),
                'color': _color_from_index(int(c.ColorTableIndex or 0)),
                'label': c.Comment or '',
                'time': int(c.InMsec) / 1000.0,
                'beat_index': 0,
                'confidence': 1.0,
            })

    return {
        'ok': True,
        'bpm': beat_grid.bpm,
        'duration': audio.duration,
        'beat_times': beat_grid.beat_times.tolist(),
        'cue_points': existing_cues,
    }


def _autocue_analyze(path: str, sensitivity: str) -> dict:
    """Run full autocue analysis: load audio, detect drops, calculate cues."""
    import sys
    from pathlib import Path
    from audio import load_audio
    from beatgrid import load_beatgrid
    from drops import detect_drops, detect_breakdown
    from cues import calculate_cue_points

    track_path = Path(path)
    audio = load_audio(track_path)
    beat_grid = load_beatgrid(track_path)

    print(f"[autocue_debug] duration={audio.duration:.1f}s  bpm={beat_grid.bpm:.2f}  beats={len(beat_grid.beat_times)}  beat_times[0:3]={beat_grid.beat_times[:3].tolist()}", file=sys.stderr)

    drop1, drop2, features = detect_drops(audio, beat_grid, sensitivity=sensitivity)
    print(f"[autocue_debug] drop1: time={drop1.time:.2f}s  beat_idx={drop1.beat_index}  conf={drop1.confidence:.2f}", file=sys.stderr)
    if drop2:
        print(f"[autocue_debug] drop2: time={drop2.time:.2f}s  beat_idx={drop2.beat_index}  conf={drop2.confidence:.2f}", file=sys.stderr)
    else:
        print("[autocue_debug] drop2: not detected", file=sys.stderr)

    breakdown = detect_breakdown(audio, beat_grid, features, drop1, drop2)
    print(f"[autocue_debug] breakdown: time={breakdown.time:.2f}s  beat_idx={breakdown.beat_index}", file=sys.stderr)

    cue_points = calculate_cue_points(drop1, drop2, breakdown, beat_grid)
    for cp in cue_points:
        print(f"[autocue_debug] cue {cp.number} ({cp.color}/{cp.label}): time={cp.time:.2f}s  beat_idx={cp.beat_index}", file=sys.stderr)

    return {
        'ok': True,
        'bpm': beat_grid.bpm,
        'duration': audio.duration,
        'beat_times': beat_grid.beat_times.tolist() if beat_grid.beat_times is not None else [],
        'cue_points': [
            {
                'number': cp.number,
                'color': cp.color,
                'label': cp.label,
                'time': cp.time,
                'beat_index': cp.beat_index,
                'confidence': getattr(cp, 'confidence', 1.0),
            }
            for cp in cue_points
        ],
    }


def _autocue_save(path: str, cue_points_raw: list) -> dict:
    """Write cue points to the Rekordbox database."""
    from pathlib import Path
    from cues import CuePoint
    from rekordbox_writer import write_hot_cues

    track_path = Path(path)
    try:
        cue_points = [
            CuePoint(
                number=cp['number'],
                color=cp['color'],
                time=cp['time'],
                beat_index=cp['beat_index'],
                label=cp['label'],
            )
            for cp in cue_points_raw
        ]
        write_hot_cues(track_path, cue_points)
        return {'ok': True}
    except (RuntimeError, ValueError, KeyError) as e:
        return {'ok': False, 'error': str(e)}


def _model_status() -> dict:
    """Check if the CUE-DETR model is already downloaded."""
    from boundaries import is_model_cached
    return {'ok': True, 'cached': is_model_cached()}


_download_in_progress = False


def _model_download_streaming():
    """Download CUE-DETR model, streaming progress as JSON lines."""
    global _download_in_progress
    from boundaries import is_model_cached, download_model

    if _download_in_progress:
        print(json.dumps({'ok': False, 'error': 'Download already in progress'}), flush=True)
        return

    if is_model_cached():
        print(json.dumps({'ok': True, 'status': 'complete', 'progress': 1.0}), flush=True)
        return

    _download_in_progress = True
    last_pct = [0]

    def on_progress(downloaded, total):
        pct = int(100 * downloaded / total) if total > 0 else 0
        if pct > last_pct[0]:
            last_pct[0] = pct
            print(json.dumps({
                'ok': True,
                'status': 'downloading',
                'progress': round(downloaded / total, 3) if total > 0 else 0,
                'downloaded': downloaded,
                'total': total,
            }), flush=True)

    try:
        download_model(progress_callback=on_progress)
        print(json.dumps({'ok': True, 'status': 'complete', 'progress': 1.0}), flush=True)
    except Exception as e:
        print(json.dumps({'ok': False, 'error': str(e)}), flush=True)
    finally:
        _download_in_progress = False


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            cmd = json.loads(line)
            if cmd.get('cmd') == 'model_download':
                _model_download_streaming()
            else:
                result = handle(cmd)
                print(json.dumps(result), flush=True)
        except Exception as e:
            result = {'ok': False, 'error': str(e)}
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
