interface QueueProps {
  songs: string[];
  highlightedIndex: number;
  loadedIndex: number;
  onHighlight: (index: number) => void;
  onLoad: (index: number) => void;
}

export default function Queue({ songs, highlightedIndex, loadedIndex, onHighlight, onLoad }: QueueProps) {
  return (
    <div
      role="list"
      aria-label="Song queue"
      style={{
        width: "220px",
        borderRight: "1px solid var(--border)",
        overflowY: "auto",
        padding: "8px 0",
        flexShrink: 0,
      }}
    >
      {songs.map((song, i) => {
        const isLoaded = i === loadedIndex;
        const isHighlighted = i === highlightedIndex && !isLoaded;
        return (
          <div
            key={song}
            role="listitem"
            className="queue-item"
            title={song}
            tabIndex={0}
            onClick={() => onHighlight(i)}
            onDoubleClick={() => onLoad(i)}
            onKeyDown={(e) => {
              if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); onLoad(i); }
              if (e.key === " ") { e.preventDefault(); e.stopPropagation(); onHighlight(i); }
            }}
            aria-current={isLoaded ? "true" : undefined}
            style={{
              padding: "8px 16px",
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
            }}
          >
            {song}
          </div>
        );
      })}
    </div>
  );
}
