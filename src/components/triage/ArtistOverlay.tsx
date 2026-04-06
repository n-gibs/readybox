import { useRef, useEffect } from "react";

interface ArtistOverlayProps {
  visible: boolean;
  suggested: string;
  onConfirm: (artist: string) => void;
  onCancel: () => void;
}

export default function ArtistOverlay({ visible, suggested, onConfirm, onCancel }: ArtistOverlayProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (visible) {
      const input = inputRef.current;
      if (input) {
        input.value = suggested;
        setTimeout(() => input.focus(), 50);
      }
    }
  }, [visible, suggested]);

  if (!visible) return null;

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const value = inputRef.current?.value.trim();
      if (value) onConfirm(value);
    }
    if (e.key === "Escape") onCancel();
  };

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="overlay-heading"
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.75)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 50 }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "10px", padding: "24px", width: "340px" }}>
        <h3 id="overlay-heading" style={{ fontFamily: "'Righteous', cursive", fontSize: "15px", marginBottom: "14px" }}>
          Who's the artist?
        </h3>
        <input ref={inputRef} type="text" placeholder="Artist name" autoComplete="off" spellCheck={false}
          onKeyDown={handleKeyDown}
          style={{ width: "100%", background: "var(--bg)", border: "1px solid var(--border)", color: "var(--text)", padding: "10px 12px", borderRadius: "6px", fontFamily: "'Poppins', sans-serif", fontSize: "14px" }} />
        <p style={{ fontSize: "11px", color: "var(--muted)", marginTop: "10px" }}>
          [Enter] Confirm · [Esc] Cancel
        </p>
      </div>
    </div>
  );
}
