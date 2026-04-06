import { useState, useEffect, useCallback } from "react";
import SongBrowser from "./SongBrowser";
import SensitivityControl from "./SensitivityControl";
import CuePointList from "./CuePointList";
import SaveButton from "./SaveButton";
import {
  autocueList,
  autocueLoad,
  autocueAnalyze,
  autocueSave,
  convertFileSrc,
} from "../../lib/invoke";
import type {
  SongGroup,
  SongEntry,
  CuePoint,
  Sensitivity,
  AutocueSaveResponse,
} from "../../lib/types";

type ViewState =
  | "empty"
  | "not_analyzed"
  | "loading"
  | "loaded"
  | "analyzing"
  | "review"
  | "saving"
  | "saved";

interface AutocueTabProps {
  onLoadSong: (url: string, fileName: string, cues: CuePoint[], beats: number[]) => void;
  onDataChange: (cues: CuePoint[], beats: number[]) => void;
  onSeekToTime: (time: number) => void;
  active: boolean;
}

export default function AutocueTab({ onLoadSong, onDataChange, onSeekToTime, active }: AutocueTabProps) {
  const [groups, setGroups] = useState<SongGroup[]>([]);
  const [songListLoading, setSongListLoading] = useState(true);
  const [highlightedPath, setHighlightedPath] = useState<string | null>(null);
  const [selectedSong, setSelectedSong] = useState<SongEntry | null>(null);
  const [viewState, setViewState] = useState<ViewState>("empty");
  const [sensitivity, setSensitivity] = useState<Sensitivity>("medium");
  const [cuePoints, setCuePoints] = useState<CuePoint[]>([]);
  const [beatTimes, setBeatTimes] = useState<number[]>([]);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);

  useEffect(() => {
    autocueList()
      .then((result) => { if (result.ok) setGroups(result.groups); })
      .finally(() => setSongListLoading(false));
  }, []);

  const handleHighlight = useCallback((song: SongEntry) => {
    setHighlightedPath(song.path);
  }, []);

  const handleLoadSong = useCallback(async (song: SongEntry) => {
    setSelectedSong(song);
    setHighlightedPath(song.path);
    setCuePoints([]);
    setBeatTimes([]);

    const url = convertFileSrc(song.path);

    if (!song.in_rekordbox) {
      setViewState("not_analyzed");
      onLoadSong(url, song.file, [], []);
      return;
    }

    setViewState("loading");
    onLoadSong(url, song.file, [], []);

    try {
      const result = await autocueLoad(song.path);
      if (result.ok) {
        setCuePoints(result.cue_points);
        setBeatTimes(result.beat_times);
        onDataChange(result.cue_points, result.beat_times);
        setViewState("loaded");
      } else {
        setViewState("not_analyzed");
      }
    } catch {
      setViewState("not_analyzed");
    }
  }, [onLoadSong, onDataChange]);

  const handleDetectDrops = useCallback(async () => {
    if (!selectedSong) return;
    setViewState("analyzing");
    setAnalyzeError(null);
    try {
      const result = await autocueAnalyze(selectedSong.path, sensitivity);
      if (result.ok) {
        setCuePoints(result.cue_points);
        setBeatTimes(result.beat_times);
        onDataChange(result.cue_points, result.beat_times);
        setViewState("review");
      } else {
        setAnalyzeError(result.error ?? "Analysis failed");
        setViewState("loaded");
      }
    } catch (e) {
      setAnalyzeError(e instanceof Error ? e.message : "Analysis failed");
      setViewState("loaded");
    }
  }, [selectedSong, sensitivity, onDataChange]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!active) return;
      if (
        e.key === "d" &&
        !e.metaKey && !e.ctrlKey && !e.altKey &&
        (viewState === "loaded" || viewState === "review")
      ) {
        handleDetectDrops();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [active, viewState, handleDetectDrops]);

  const handleSensitivityChange = useCallback(async (newSensitivity: Sensitivity) => {
    setSensitivity(newSensitivity);
    if (!selectedSong || viewState !== "review") return;
    setViewState("analyzing");
    try {
      const result = await autocueAnalyze(selectedSong.path, newSensitivity);
      if (result.ok) {
        setCuePoints(result.cue_points);
        setBeatTimes(result.beat_times);
        onDataChange(result.cue_points, result.beat_times);
        setViewState("review");
      }
    } catch {
      setViewState("review");
    }
  }, [selectedSong, viewState, onDataChange]);

  const handleNudge = useCallback((cueNumber: number, direction: -1 | 1) => {
    setCuePoints((prev) => {
      const next = prev.map((cue) => {
        if (cue.number !== cueNumber) return cue;
        const newBeatIndex = Math.max(0, Math.min(cue.beat_index + direction, beatTimes.length - 1));
        return { ...cue, beat_index: newBeatIndex, time: beatTimes[newBeatIndex] ?? cue.time };
      });
      onDataChange(next, beatTimes);
      return next;
    });
  }, [beatTimes, onDataChange]);

  const handleCueClick = useCallback((cue: CuePoint) => {
    onSeekToTime(cue.time);
  }, [onSeekToTime]);

  const handleSave = useCallback(async (): Promise<AutocueSaveResponse> => {
    if (!selectedSong) return { ok: false, error: "No song selected" };
    return autocueSave(selectedSong.path, cuePoints);
  }, [selectedSong, cuePoints]);

  const showContent =
    viewState === "loaded" ||
    viewState === "review" ||
    viewState === "saving" ||
    viewState === "saved";

  return (
    <div style={{ display: "flex", flex: 1, overflow: "hidden", minHeight: 0 }}>
      <SongBrowser
        groups={groups}
        highlightedPath={highlightedPath}
        loadedPath={selectedSong?.path ?? null}
        onHighlight={handleHighlight}
        onLoad={handleLoadSong}
        loading={songListLoading}
      />

      <div style={{ flex: 1, overflowY: "auto", padding: "16px 24px 24px", display: "flex", flexDirection: "column", gap: "16px", minHeight: 0 }}>
        {viewState === "not_analyzed" && (
          <div style={{ fontSize: "13px", color: "var(--muted)", padding: "12px 16px", background: "var(--surface)", borderRadius: "8px", textAlign: "center" }}>
            This track hasn't been analyzed in Rekordbox yet. Import and analyze it first.
          </div>
        )}

        {viewState === "loading" && (
          <div style={{ fontSize: "13px", color: "var(--muted)", display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ animation: "spin 1s linear infinite" }}>⟳</span>
            Loading beat grid...
          </div>
        )}

        {viewState === "analyzing" && (
          <div style={{ fontSize: "13px", color: "var(--muted)", display: "flex", alignItems: "center", gap: "8px" }}>
            <span>Detecting drops...</span>
          </div>
        )}

        {showContent && (
          <>
            {viewState === "loaded" && (
              <>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                  <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                    <button
                      onClick={handleDetectDrops}
                      style={{
                        padding: "8px 20px",
                        background: "var(--accent, #4a90e2)",
                        color: "#fff",
                        border: "none",
                        borderRadius: "6px",
                        fontSize: "13px",
                        cursor: "pointer",
                        fontWeight: 500,
                      }}
                    >
                      Detect Drops
                    </button>
                    <span style={{ fontSize: "11px", color: "var(--muted)" }}>
                      or press{" "}
                      <kbd style={{ padding: "1px 5px", borderRadius: "3px", border: "1px solid var(--muted)", fontSize: "11px" }}>D</kbd>
                    </span>
                  </div>
                  <SensitivityControl value={sensitivity} onChange={handleSensitivityChange} disabled={false} />
                </div>
                {analyzeError && (
                  <div style={{ fontSize: "12px", color: "var(--danger)", padding: "8px 12px", background: "var(--surface)", borderRadius: "6px" }}>
                    {analyzeError}
                  </div>
                )}
              </>
            )}

            {viewState === "review" && (
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <span style={{ fontSize: "11px", color: "var(--muted)" }}>Sensitivity</span>
                <SensitivityControl value={sensitivity} onChange={handleSensitivityChange} disabled={false} />
              </div>
            )}

            {cuePoints.length > 0 && (
              <CuePointList
                cuePoints={cuePoints}
                beatTimes={beatTimes}
                onCueClick={handleCueClick}
                onNudge={handleNudge}
              />
            )}

            {viewState === "review" && (
              <SaveButton onSave={handleSave} disabled={cuePoints.length === 0} />
            )}
          </>
        )}
      </div>
    </div>
  );
}
