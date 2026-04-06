import { useState, useEffect, useCallback, useRef } from "react";
import Queue from "./Queue";
import GenreGrid from "./GenreGrid";
import ArtistOverlay from "./ArtistOverlay";
import { listSongs, getArtist, organize, deleteSong, convertFileSrc } from "../../lib/invoke";
import { GENRE_MAP, type Genre } from "../../lib/genres";

interface TriageTabProps {
  onSongCountChange: (count: number) => void;
  onLoadSong: (url: string, fileName: string) => void;
  onPause: () => void;
  active: boolean;
}

export default function TriageTab({ onSongCountChange, onLoadSong, onPause, active }: TriageTabProps) {
  const [songs, setSongs] = useState<string[]>([]);
  const [songsDir, setSongsDir] = useState("");
  const [loadedIndex, setLoadedIndex] = useState(-1);
  const [highlightedIndex, setHighlightedIndex] = useState(-1);
  const [artistData, setArtistData] = useState<{ artist: string; suggested: string }>({
    artist: "",
    suggested: "",
  });
  const [overlayVisible, setOverlayVisible] = useState(false);
  const [pendingGenre, setPendingGenre] = useState<Genre | null>(null);

  useEffect(() => {
    listSongs().then((result) => {
      const list = result.songs || [];
      const dir = result.directory || "";
      setSongs(list);
      setSongsDir(dir);
      onSongCountChange(list.length);
      if (list.length) loadSongData(0, list, dir);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadingIndexRef = useRef(-1);

  const loadSongData = useCallback(
    async (index: number, songList: string[], dir: string) => {
      if (index < 0 || index >= songList.length) return;
      setLoadedIndex(index);
      setHighlightedIndex(index);
      loadingIndexRef.current = index;
      const file = songList[index];
      onLoadSong(convertFileSrc(`${dir}/${file}`), file);
      const result = await getArtist(file);
      // Discard result if the user moved to a different song while this was in-flight
      if (loadingIndexRef.current !== index) return;
      setArtistData({ artist: result.artist, suggested: result.suggested });
    },
    [onLoadSong]
  );

  const handleHighlight = useCallback((i: number) => {
    setHighlightedIndex(i);
  }, []);

  const handleLoad = useCallback(
    (i: number) => loadSongData(i, songs, songsDir),
    [songs, songsDir, loadSongData]
  );

  const advanceQueue = useCallback(
    (currentSongs: string[], currentIdx: number) => {
      const remaining = [...currentSongs];
      remaining.splice(currentIdx, 1);
      setSongs(remaining);
      onSongCountChange(remaining.length);
      if (remaining.length === 0) {
        setLoadedIndex(-1);
        setHighlightedIndex(-1);
      } else {
        const nextIdx = Math.min(currentIdx, remaining.length - 1);
        loadSongData(nextIdx, remaining, songsDir);
      }
    },
    [songsDir, onSongCountChange, loadSongData]
  );

  const doOrganize = useCallback(
    async (file: string, genre: Genre, artist: string, currentSongs: string[], currentIdx: number) => {
      onPause();
      await organize(file, genre.name, artist);
      advanceQueue(currentSongs, currentIdx);
    },
    [onPause, advanceQueue]
  );

  const handleGenreSelect = useCallback(
    async (genre: Genre) => {
      if (loadedIndex < 0 || songs.length === 0) return;
      if (!artistData.artist) {
        setPendingGenre(genre);
        setOverlayVisible(true);
        return;
      }
      await doOrganize(songs[loadedIndex], genre, artistData.artist, songs, loadedIndex);
    },
    [loadedIndex, songs, artistData, doOrganize]
  );

  const handleArtistConfirm = useCallback(
    async (artist: string) => {
      setOverlayVisible(false);
      if (!pendingGenre) return;
      const genre = pendingGenre;
      setPendingGenre(null);
      await doOrganize(songs[loadedIndex], genre, artist, songs, loadedIndex);
    },
    [pendingGenre, songs, loadedIndex, doOrganize]
  );

  const handleArtistCancel = useCallback(() => {
    setOverlayVisible(false);
    setPendingGenre(null);
  }, []);

  const handleDelete = useCallback(async () => {
    if (loadedIndex < 0 || songs.length === 0) return;
    onPause();
    await deleteSong(songs[loadedIndex]);
    advanceQueue(songs, loadedIndex);
  }, [loadedIndex, songs, onPause, advanceQueue]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (!active || overlayVisible) return;
      const key = e.key.toLowerCase();
      if (key === "d" && songs.length > 0) { handleDelete(); return; }
      const genre = GENRE_MAP.get(key);
      if (genre) handleGenreSelect(genre);
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [active, overlayVisible, songs, handleDelete, handleGenreSelect]);

  const isEmpty = songs.length === 0 && loadedIndex === -1;

  return (
    <div style={{ display: "flex", flex: 1, overflow: "hidden", minHeight: 0 }}>
      <Queue
        songs={songs}
        highlightedIndex={highlightedIndex}
        loadedIndex={loadedIndex}
        onHighlight={handleHighlight}
        onLoad={handleLoad}
      />

      <div style={{ flex: 1, overflowY: "auto", padding: "16px 24px 24px", display: "flex", flexDirection: "column", gap: "20px", minHeight: 0 }}>
        {isEmpty ? (
          <div
            role="status"
            aria-live="polite"
            style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column", gap: "10px", color: "var(--muted)" }}
          >
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="var(--success)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polyline points="20 6 9 17 4 12" />
            </svg>
            <div style={{ fontFamily: "'Righteous', cursive", fontSize: "20px", color: "var(--text)" }}>All done!</div>
            <div>Your queue is empty.</div>
          </div>
        ) : (
          <>
            <GenreGrid onGenreSelect={handleGenreSelect} disabled={overlayVisible} />
            <button
              onClick={handleDelete}
              className="danger-btn"
              aria-label="Delete song and move to Trash"
              style={{
                alignSelf: "flex-start",
                background: "transparent",
                border: "1px solid var(--danger)",
                color: "var(--danger)",
                padding: "7px 16px",
                borderRadius: "6px",
                cursor: "pointer",
                fontFamily: "'Poppins', sans-serif",
                fontSize: "12px",
              }}
            >
              [D] Delete → Trash
            </button>
          </>
        )}
      </div>

      <ArtistOverlay
        visible={overlayVisible}
        suggested={artistData.suggested}
        onConfirm={handleArtistConfirm}
        onCancel={handleArtistCancel}
      />
    </div>
  );
}
