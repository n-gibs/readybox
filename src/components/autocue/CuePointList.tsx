import type { CuePoint } from "../../lib/types";

const CUE_COLORS: Record<string, string> = {
  green: "rgb(40, 226, 20)",
  yellow: "rgb(226, 214, 20)",
  orange: "rgb(226, 128, 20)",
  red: "rgb(226, 20, 20)",
  blue: "rgb(20, 100, 226)",
};

interface CuePointListProps {
  cuePoints: CuePoint[];
  beatTimes: number[];
  onCueClick: (cue: CuePoint) => void;
  onNudge: (cueNumber: number, direction: -1 | 1) => void;
}

function formatTime(secs: number): string {
  const m = Math.floor(secs / 60);
  const s = (secs % 60).toFixed(1).padStart(4, "0");
  return `${m}:${s}`;
}

export default function CuePointList({
  cuePoints,
  beatTimes: _beatTimes,
  onCueClick,
  onNudge,
}: CuePointListProps) {
  if (cuePoints.length === 0) return null;

  return (
    <div
      style={{
        background: "var(--surface)",
        borderRadius: "8px",
        padding: "12px",
      }}
    >
      {cuePoints.map((cue) => (
        <div
          key={cue.number}
          onClick={() => onCueClick(cue)}
          style={{
            display: "flex",
            alignItems: "center",
            gap: "10px",
            padding: "6px 4px",
            cursor: "pointer",
            borderBottom: "1px solid var(--border)",
          }}
        >
          {/* Slot number */}
          <span style={{ fontSize: "11px", color: "var(--muted)", width: "16px" }}>
            {cue.number}
          </span>

          {/* Color dot */}
          <span
            style={{
              width: "8px",
              height: "8px",
              borderRadius: "50%",
              background: CUE_COLORS[cue.color] ?? "white",
              flexShrink: 0,
            }}
          />

          {/* Label */}
          <span style={{ fontSize: "12px", width: "80px" }}>{cue.label}</span>

          {/* Timestamp */}
          <span
            style={{
              fontSize: "12px",
              color: "var(--muted)",
              fontVariantNumeric: "tabular-nums",
              width: "50px",
            }}
          >
            {formatTime(cue.time)}
          </span>

          {/* Confidence badge */}
          {cue.confidence < 0.3 && (
            <span
              style={{
                fontSize: "11px",
                color: "var(--muted)",
                background: "var(--bg)",
                padding: "1px 6px",
                borderRadius: "4px",
              }}
            >
              low
            </span>
          )}

          {/* Nudge buttons */}
          <div style={{ marginLeft: "auto", display: "flex", gap: "4px" }}>
            <button
              aria-label={`Nudge ${cue.label} back one beat`}
              onClick={(e) => {
                e.stopPropagation();
                onNudge(cue.number, -1);
              }}
              style={{
                background: "var(--bg)",
                border: "1px solid var(--border)",
                color: "var(--text)",
                width: "28px",
                height: "28px",
                borderRadius: "4px",
                cursor: "pointer",
                fontSize: "12px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              {"\u2212"}
            </button>
            <button
              aria-label={`Nudge ${cue.label} forward one beat`}
              onClick={(e) => {
                e.stopPropagation();
                onNudge(cue.number, 1);
              }}
              style={{
                background: "var(--bg)",
                border: "1px solid var(--border)",
                color: "var(--text)",
                width: "28px",
                height: "28px",
                borderRadius: "4px",
                cursor: "pointer",
                fontSize: "12px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              +
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
