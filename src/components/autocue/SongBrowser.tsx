import { useState } from "react";
import type { SongGroup, SongEntry } from "../../lib/types";

interface SongBrowserProps {
  groups: SongGroup[];
  highlightedPath: string | null;
  loadedPath: string | null;
  onHighlight: (song: SongEntry) => void;
  onLoad: (song: SongEntry) => void;
  loading: boolean;
}

function StatusDot({ song }: { song: SongEntry }) {
  if (song.has_cues) {
    return <span aria-label="Has cue points" style={{ color: "var(--success)", fontSize: "10px" }}>{"\u2713"}</span>;
  }
  if (song.in_rekordbox) {
    return <span aria-label="In Rekordbox" style={{ color: "var(--primary)", fontSize: "10px" }}>{"\u25CF"}</span>;
  }
  return <span aria-label="Not analyzed" style={{ color: "var(--muted)", fontSize: "10px" }}>{"\u25CB"}</span>;
}

export default function SongBrowser({
  groups,
  highlightedPath,
  loadedPath,
  onHighlight,
  onLoad,
  loading,
}: SongBrowserProps) {
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());

  const toggleFolder = (folder: string) => {
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(folder)) next.delete(folder);
      else next.add(folder);
      return next;
    });
  };

  return (
    <div
      style={{
        width: "220px",
        borderRight: "1px solid var(--border)",
        overflowY: "auto",
        padding: "8px 0",
        flexShrink: 0,
        minHeight: 0,
      }}
    >
      {loading && (
        <div style={{ padding: "16px", color: "var(--muted)", fontSize: "11px" }}>
          Loading songs...
        </div>
      )}
      {!loading && groups.length === 0 && (
        <div style={{ padding: "16px", color: "var(--muted)", fontSize: "11px" }}>
          No organized songs found
        </div>
      )}
      {groups.map((group) => (
        <div key={group.folder}>
          <div
            role="button"
            className="folder-header"
            tabIndex={0}
            aria-expanded={!collapsed.has(group.folder)}
            onClick={() => toggleFolder(group.folder)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); toggleFolder(group.folder); }
            }}
            style={{
              padding: "6px 12px",
              fontSize: "10px",
              fontWeight: 600,
              color: "var(--muted)",
              cursor: "pointer",
              letterSpacing: "0.5px",
              textTransform: "uppercase",
              display: "flex",
              alignItems: "center",
              gap: "4px",
              transition: "color 0.1s",
            }}
          >
            <span style={{ fontSize: "10px" }}>
              {collapsed.has(group.folder) ? "\u25B6" : "\u25BC"}
            </span>
            {group.folder}
            <span style={{ marginLeft: "auto", fontWeight: 400 }}>
              {group.songs.length}
            </span>
          </div>
          {!collapsed.has(group.folder) &&
            group.songs.map((song) => {
              const isLoaded = loadedPath === song.path;
              const isHighlighted = highlightedPath === song.path && !isLoaded;
              return (
                <div
                  key={song.path}
                  className="queue-item"
                  tabIndex={0}
                  onClick={() => onHighlight(song)}
                  onDoubleClick={() => onLoad(song)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); onLoad(song); }
                    if (e.key === " ") { e.preventDefault(); e.stopPropagation(); onHighlight(song); }
                  }}
                  aria-current={isLoaded ? "true" : undefined}
                  style={{
                    padding: "7px 12px 7px 20px",
                    fontSize: "11px",
                    color: isLoaded || isHighlighted ? "var(--text)" : "var(--muted)",
                    cursor: "pointer",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    borderLeft: `3px solid ${isLoaded ? "var(--action)" : "transparent"}`,
                    background: isLoaded
                      ? "rgba(249,115,22,0.08)"
                      : isHighlighted
                      ? "rgba(255,255,255,0.05)"
                      : "transparent",
                    display: "flex",
                    alignItems: "center",
                    gap: "6px",
                  }}
                  title={song.file}
                >
                  <StatusDot song={song} />
                  {song.file}
                </div>
              );
            })}
        </div>
      ))}
    </div>
  );
}
