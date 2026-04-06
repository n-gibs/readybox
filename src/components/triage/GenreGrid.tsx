import { useState, useCallback } from "react";
import { GENRES, type Genre } from "../../lib/genres";

interface GenreGridProps {
  onGenreSelect: (genre: Genre) => void;
  disabled: boolean;
}

// Subtle color tints per genre category
const GENRE_TINTS: Record<string, string> = {
  "1": "rgba(37,99,235,0.12)",   // House family → blue
  "2": "rgba(37,99,235,0.12)",
  "3": "rgba(37,99,235,0.12)",
  "4": "rgba(37,99,235,0.12)",
  "5": "rgba(37,99,235,0.12)",
  "6": "rgba(37,99,235,0.12)",
  "7": "rgba(37,99,235,0.12)",
  "8": "rgba(37,99,235,0.12)",
  "9": "rgba(37,99,235,0.12)",
  "q": "rgba(239,68,68,0.12)",   // Trap / bass → red
  "w": "rgba(249,115,22,0.12)",  // Future Bass → orange
  "e": "rgba(239,68,68,0.12)",   // Dubstep → red
  "r": "rgba(239,68,68,0.12)",   // Melodic Dubstep → red
  "t": "rgba(139,92,246,0.12)",  // Trance → purple
  "y": "rgba(139,92,246,0.12)",  // Techno → purple
  "u": "rgba(34,197,94,0.12)",   // Chill → green
  "i": "rgba(234,179,8,0.12)",   // D&B → yellow
  "o": "rgba(234,179,8,0.12)",   // UK Garage → yellow
  "p": "rgba(236,72,153,0.12)",  // Dance → pink
  "a": "rgba(236,72,153,0.12)",  // Dance Pop → pink
  "s": "rgba(236,72,153,0.12)",  // Pop → pink
  "f": "rgba(6,182,212,0.12)",   // Electronica → cyan
};

const GENRE_ACCENT: Record<string, string> = {
  "1": "#2563EB", "2": "#2563EB", "3": "#2563EB", "4": "#2563EB",
  "5": "#2563EB", "6": "#2563EB", "7": "#2563EB", "8": "#2563EB", "9": "#2563EB",
  "q": "#EF4444", "e": "#EF4444", "r": "#EF4444",
  "w": "#F97316",
  "t": "#8B5CF6", "y": "#8B5CF6",
  "u": "#22C55E",
  "i": "#EAB308", "o": "#EAB308",
  "p": "#EC4899", "a": "#EC4899", "s": "#EC4899",
  "f": "#06B6D4",
};

export default function GenreGrid({ onGenreSelect, disabled }: GenreGridProps) {
  const [flashKey, setFlashKey] = useState<string | null>(null);

  const handleClick = useCallback(
    (genre: Genre) => {
      if (disabled) return;
      setFlashKey(genre.key);
      setTimeout(() => setFlashKey(null), 200);
      onGenreSelect(genre);
    },
    [onGenreSelect, disabled]
  );

  return (
    <div>
      <h2 style={{ fontFamily: "'Righteous', cursive", fontSize: "11px", color: "var(--muted)", letterSpacing: "1.5px", textTransform: "uppercase", marginBottom: "10px" }}>
        Genre Shortcuts
      </h2>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "6px" }}>
        {GENRES.map((g) => {
          const isFlash = flashKey === g.key;
          const tint = GENRE_TINTS[g.key] ?? "var(--surface)";
          const accent = GENRE_ACCENT[g.key] ?? "var(--action)";
          return (
            <button
              key={g.key}
              className="genre-btn"
              onClick={() => handleClick(g)}
              disabled={disabled}
              aria-label={`${g.name} (key: ${g.key.toUpperCase()})`}
              style={{
                background: isFlash ? "var(--action)" : tint,
                border: `1px solid ${isFlash ? "var(--action)" : "var(--border)"}`,
                color: isFlash ? "white" : "var(--text)",
                padding: "7px 10px",
                borderRadius: "6px",
                cursor: disabled ? "default" : "pointer",
                fontFamily: "'Poppins', sans-serif",
                fontSize: "11px",
                textAlign: "left",
                display: "flex",
                gap: "6px",
                alignItems: "center",
                whiteSpace: "nowrap",
                overflow: "hidden",
                opacity: disabled ? 0.5 : 1,
              }}
            >
              <span style={{ color: isFlash ? "white" : accent, fontWeight: 600, fontSize: "11px", minWidth: "12px", flexShrink: 0 }}>
                {g.key.toUpperCase()}
              </span>
              {g.name}
            </button>
          );
        })}
      </div>
    </div>
  );
}
