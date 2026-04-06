import { useRef, useEffect, useCallback, useState, forwardRef, useImperativeHandle } from "react";
import WaveSurfer from "wavesurfer.js";
import type { CuePoint } from "../../lib/types";

export interface WaveformViewHandle {
  seekToTime: (time: number) => void;
  pause: () => void;
}

const CUE_COLORS: Record<string, string> = {
  green: "rgb(40, 226, 20)",
  yellow: "rgb(226, 214, 20)",
  orange: "rgb(226, 128, 20)",
  red: "rgb(226, 20, 20)",
  blue: "rgb(20, 100, 226)",
};

const MIN_ZOOM = 50;
const MAX_ZOOM = 1500;
const ZOOM_STEP = 50;
const DEFAULT_ZOOM = 50;

interface WaveformViewProps {
  audioUrl: string | null;
  cuePoints: CuePoint[];
  beatTimes?: number[];
  onReady?: () => void;
  onCueClick?: (cue: CuePoint) => void;
}

const WaveformView = forwardRef<WaveformViewHandle, WaveformViewProps>(function WaveformView({
  audioUrl,
  cuePoints,
  beatTimes,
  onReady,
  onCueClick,
}, ref) {
  const containerRef = useRef<HTMLDivElement>(null);
  const wsRef = useRef<WaveSurfer | null>(null);
  const beatCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const cueElemsRef = useRef<HTMLElement[]>([]);

  // Keep stable refs so imperative DOM callbacks always see fresh values
  const cuePointsRef = useRef<CuePoint[]>(cuePoints);
  const durationRef = useRef(0);
  const onCueClickRef = useRef(onCueClick);
  useEffect(() => { cuePointsRef.current = cuePoints; }, [cuePoints]);
  useEffect(() => { onCueClickRef.current = onCueClick; }, [onCueClick]);

  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [zoom, setZoom] = useState(DEFAULT_ZOOM);
  const [isLoading, setIsLoading] = useState(false);

  // Render everything that lives inside ws.getWrapper()
  const renderOverlay = useCallback(() => {
    const ws = wsRef.current;
    const dur = durationRef.current;
    if (!ws || !dur) return;

    const wrapper = ws.getWrapper() as HTMLElement;
    const totalWidth = wrapper.scrollWidth;
    const height = wrapper.clientHeight;

    // --- Beat grid canvas ---
    const canvas = beatCanvasRef.current;
    if (!canvas) return;
    canvas.width = totalWidth;
    canvas.height = height;

    // --- Cue markers ---
    cueElemsRef.current.forEach((el) => el.remove());
    cueElemsRef.current = [];

    cuePointsRef.current.forEach((cue) => {
      const x = Math.round((cue.time / dur) * totalWidth);
      const color = CUE_COLORS[cue.color] ?? "white";

      const wrap = document.createElement("div");
      wrap.style.cssText = `position:absolute;left:${x}px;top:0;bottom:0;width:10px;margin-left:-4px;cursor:pointer;z-index:10;display:flex;justify-content:center;`;

      const line = document.createElement("div");
      line.style.cssText = `width:2px;height:100%;background:${color};opacity:0.85;pointer-events:none;`;

      const flag = document.createElement("div");
      flag.style.cssText = `position:absolute;top:0;left:0;background:${color};color:black;font-size:8px;font-weight:700;padding:1px 3px;border-radius:2px;white-space:nowrap;pointer-events:none;`;
      flag.textContent = cue.label;

      wrap.appendChild(line);
      wrap.appendChild(flag);
      wrap.addEventListener("click", () => {
        const w = wsRef.current;
        const d = durationRef.current;
        if (!w || !d) return;
        w.seekTo(cue.time / d);
        w.play();
        onCueClickRef.current?.(cue);
      });

      wrapper.appendChild(wrap);
      cueElemsRef.current.push(wrap);
    });
  }, []); // no deps — reads everything via refs

  // Beat drawing is separate so it can access the latest beatTimes from closure
  const drawBeats = useCallback(
    (beatTimes: number[] | undefined) => {
      const canvas = beatCanvasRef.current;
      const dur = durationRef.current;
      if (!canvas || !dur || !beatTimes?.length) return;

      const totalWidth = canvas.width; // already sized by renderOverlay
      const height = canvas.height;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      ctx.clearRect(0, 0, totalWidth, height);
      beatTimes.forEach((t, i) => {
        const x = (t / dur) * totalWidth;
        const isDownbeat = i % 4 === 0;
        ctx.strokeStyle = isDownbeat
          ? "rgba(255,255,255,0.40)"
          : "rgba(255,255,255,0.14)";
        ctx.lineWidth = isDownbeat ? 1.5 : 0.75;
        ctx.beginPath();
        ctx.moveTo(x, isDownbeat ? 0 : height * 0.25);
        ctx.lineTo(x, isDownbeat ? height : height * 0.75);
        ctx.stroke();
      });
    },
    []
  );

  // Initialize WaveSurfer once
  useEffect(() => {
    if (!containerRef.current) return;

    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: "#2563EB",
      progressColor: "#3b82f6",
      cursorColor: "#F8FAFC",
      cursorWidth: 1,
      barWidth: 2,
      barGap: 1,
      barRadius: 2,
      height: 120,
      normalize: true,
      backend: "WebAudio",
      minPxPerSec: DEFAULT_ZOOM,
    });

    ws.on("ready", () => {
      const dur = ws.getDuration();
      durationRef.current = dur;
      setDuration(dur);
      setIsLoading(false);

      const wrapper = ws.getWrapper() as HTMLElement;
      wrapper.style.position = "relative";

      // Remove stale canvas from a previous song load, then inject a fresh one
      beatCanvasRef.current?.remove();
      const canvas = document.createElement("canvas");
      canvas.style.cssText =
        "position:absolute;top:0;left:0;pointer-events:none;z-index:5;";
      wrapper.appendChild(canvas);
      beatCanvasRef.current = canvas;

      onReady?.();
    });

    ws.on("timeupdate", (t) => setCurrentTime(t));
    ws.on("play", () => setPlaying(true));
    ws.on("pause", () => setPlaying(false));
    ws.on("finish", () => setPlaying(false));
    ws.on("error", () => setIsLoading(false));

    wsRef.current = ws;
    return () => {
      beatCanvasRef.current = null;
      cueElemsRef.current = [];
      ws.destroy();
      wsRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load new audio. ws.load() clears the canvas synchronously, so we:
  // 1. setIsLoading(true) → React commits the dimmed opacity to DOM
  // 2. defer ws.load() one rAF so the browser paints the dim state first
  // 3. "ready" fires → setIsLoading(false) → fade back in
  useEffect(() => {
    const ws = wsRef.current;
    if (!ws || !audioUrl) return;
    setIsLoading(true);
    setZoom(DEFAULT_ZOOM);
    const id = requestAnimationFrame(() => ws.load(audioUrl));
    return () => cancelAnimationFrame(id);
  }, [audioUrl]);

  // Apply zoom then refresh overlay
  useEffect(() => {
    const ws = wsRef.current;
    if (!ws || !duration) return;
    ws.zoom(zoom);
    requestAnimationFrame(() => {
      renderOverlay();
      drawBeats(beatTimes);
    });
  }, [zoom, duration, renderOverlay, drawBeats, beatTimes]);

  // Refresh overlay when cues or beats change (zoom effect covers zoom changes)
  useEffect(() => {
    if (!duration) return;
    requestAnimationFrame(() => {
      renderOverlay();
      drawBeats(beatTimes);
    });
  }, [cuePoints, beatTimes, duration, renderOverlay, drawBeats]);

  const seekToTime = useCallback((time: number) => {
    const ws = wsRef.current;
    const dur = durationRef.current;
    if (!ws || !dur) return;
    ws.seekTo(Math.max(0, Math.min(time, dur)) / dur);
    ws.play();
  }, []);

  useImperativeHandle(ref, () => ({
    seekToTime,
    pause: () => wsRef.current?.pause(),
  }), [seekToTime]);

  const togglePlayPause = useCallback(() => {
    wsRef.current?.playPause();
  }, []);

  useEffect(() => {
    const isInput = (t: EventTarget | null) =>
      t instanceof HTMLInputElement || t instanceof HTMLTextAreaElement;

    const onKeyDown = (e: KeyboardEvent) => {
      if (isInput(e.target)) return;
      const ws = wsRef.current;
      if (!ws) return;

      if (e.key === " ") {
        e.preventDefault();
        ws.playPause();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        const step = e.shiftKey ? 30 : 5;
        seekToTime(ws.getCurrentTime() + step);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        const step = e.shiftKey ? 30 : 5;
        seekToTime(ws.getCurrentTime() - step);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [seekToTime]);

  const formatTime = (secs: number): string => {
    if (!isFinite(secs)) return "0:00";
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  return (
    <div>
      <div
        style={{
          background: "var(--surface)",
          borderRadius: "8px",
          padding: "12px",
          borderTop: "2px solid var(--primary)",
          opacity: isLoading ? 0 : 1,
          transition: isLoading ? "none" : "opacity 0.3s",
        }}
      >
        <div ref={containerRef} style={{ width: "100%" }} />
      </div>

      {/* Playback controls + zoom */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "12px",
          marginTop: "8px",
        }}
      >
        <button
          onClick={togglePlayPause}
          aria-label={playing ? "Pause" : "Play"}
          style={{
            background: "var(--primary)",
            border: "none",
            color: "white",
            width: "34px",
            height: "34px",
            borderRadius: "50%",
            cursor: "pointer",
            fontSize: "12px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexShrink: 0,
          }}
        >
          {playing ? "\u23F8" : "\u25B6"}
        </button>

        <span
          style={{
            fontSize: "11px",
            color: "var(--muted)",
            fontVariantNumeric: "tabular-nums",
            flexShrink: 0,
          }}
        >
          {formatTime(currentTime)} / {formatTime(duration)}
        </span>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "6px",
            marginLeft: "auto",
          }}
        >
          <button
            onClick={() => setZoom((z) => Math.max(MIN_ZOOM, z - ZOOM_STEP))}
            disabled={zoom <= MIN_ZOOM}
            aria-label="Zoom out"
            style={{
              background: "transparent",
              border: "1px solid var(--muted)",
              color: "var(--muted)",
              width: "22px",
              height: "22px",
              borderRadius: "4px",
              cursor: zoom <= MIN_ZOOM ? "default" : "pointer",
              fontSize: "14px",
              lineHeight: 1,
              opacity: zoom <= MIN_ZOOM ? 0.4 : 1,
            }}
          >
            −
          </button>
          <input
            type="range"
            min={MIN_ZOOM}
            max={MAX_ZOOM}
            step={ZOOM_STEP}
            value={zoom}
            onChange={(e) => setZoom(Number(e.target.value))}
            aria-label="Zoom level"
            style={{
              width: "80px",
              cursor: "pointer",
              accentColor: "var(--primary)",
            }}
          />
          <button
            onClick={() => setZoom((z) => Math.min(MAX_ZOOM, z + ZOOM_STEP))}
            disabled={zoom >= MAX_ZOOM}
            aria-label="Zoom in"
            style={{
              background: "transparent",
              border: "1px solid var(--muted)",
              color: "var(--muted)",
              width: "22px",
              height: "22px",
              borderRadius: "4px",
              cursor: zoom >= MAX_ZOOM ? "default" : "pointer",
              fontSize: "14px",
              lineHeight: 1,
              opacity: zoom >= MAX_ZOOM ? 0.4 : 1,
            }}
          >
            +
          </button>
        </div>
      </div>
    </div>
  );
});

export default WaveformView;
