import { useState, useRef, useCallback } from "react";
import Header from "./components/Header";
import TriageTab from "./components/triage/TriageTab";
import AutocueTab from "./components/autocue/AutocueTab";
import WaveformView, { type WaveformViewHandle } from "./components/autocue/WaveformView";
import type { Tab, CuePoint } from "./lib/types";

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("triage");
  const [songCount, setSongCount] = useState(0);

  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [currentFileName, setCurrentFileName] = useState<string | null>(null);
  const [cuePoints, setCuePoints] = useState<CuePoint[]>([]);
  const [beatTimes, setBeatTimes] = useState<number[]>([]);

  const waveformRef = useRef<WaveformViewHandle>(null);

  const handleTriageLoadSong = useCallback((url: string, fileName: string) => {
    setAudioUrl(url);
    setCurrentFileName(fileName);
    setCuePoints([]);
    setBeatTimes([]);
  }, []);

  const handleAutocueLoadSong = useCallback((url: string, fileName: string, cues: CuePoint[], beats: number[]) => {
    setAudioUrl(url);
    setCurrentFileName(fileName);
    setCuePoints(cues);
    setBeatTimes(beats);
  }, []);

  const handleDataChange = useCallback((cues: CuePoint[], beats: number[]) => {
    setCuePoints(cues);
    setBeatTimes(beats);
  }, []);

  const handlePause = useCallback(() => {
    waveformRef.current?.pause();
  }, []);

  const handleSeekToTime = useCallback((time: number) => {
    waveformRef.current?.seekToTime(time);
  }, []);

  return (
    <>
      <Header activeTab={activeTab} onTabChange={setActiveTab} songCount={songCount} />

      {/* Persistent player zone */}
      <div style={{ flexShrink: 0, padding: "16px 24px 16px", background: "var(--surface)", borderBottom: "1px solid var(--border)" }}>
        <div style={{
          fontSize: "13px",
          fontWeight: 500,
          marginBottom: "10px",
          minHeight: "18px",
          color: "var(--text)",
          whiteSpace: "nowrap",
          overflow: "hidden",
          textOverflow: "ellipsis",
        }}>
          {currentFileName ?? ""}
        </div>
        {audioUrl ? (
          <WaveformView
            ref={waveformRef}
            audioUrl={audioUrl}
            cuePoints={cuePoints}
            beatTimes={beatTimes}
          />
        ) : (
          <div style={{
            height: "186px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "var(--muted)",
            fontSize: "13px",
            background: "var(--surface)",
            borderRadius: "8px",
          }}>
            Select a song to begin
          </div>
        )}
      </div>

      {/* Tab content — both always mounted to preserve state */}
      <div style={{ flex: 1, display: "flex", overflow: "hidden", minHeight: 0 }}>
        <div style={{ display: activeTab === "triage" ? "flex" : "none", flex: 1, overflow: "hidden", minHeight: 0 }}>
          <TriageTab
            onSongCountChange={setSongCount}
            onLoadSong={handleTriageLoadSong}
            onPause={handlePause}
            active={activeTab === "triage"}
          />
        </div>
        <div style={{ display: activeTab === "autocue" ? "flex" : "none", flex: 1, overflow: "hidden", minHeight: 0 }}>
          <AutocueTab
            onLoadSong={handleAutocueLoadSong}
            onDataChange={handleDataChange}
            onSeekToTime={handleSeekToTime}
            active={activeTab === "autocue"}
          />
        </div>
      </div>
    </>
  );
}
