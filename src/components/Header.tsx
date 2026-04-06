import type { Tab } from "../lib/types";

interface HeaderProps {
  activeTab: Tab;
  onTabChange: (tab: Tab) => void;
  songCount: number;
}

export default function Header({ activeTab, onTabChange, songCount }: HeaderProps) {
  return (
    <header
      style={{
        display: "flex",
        alignItems: "center",
        padding: "10px 20px",
        borderBottom: "1px solid var(--border)",
        flexShrink: 0,
        gap: "16px",
      }}
    >
      <h1
        style={{
          fontFamily: "'Righteous', cursive",
          fontSize: "18px",
          color: "var(--primary)",
          flexShrink: 0,
        }}
      >
        Readybox
      </h1>

      <div style={{ display: "flex", gap: "4px", marginLeft: "auto" }}>
        {(["triage", "autocue"] as const).map((tab) => (
          <button
            key={tab}
            className="tab-btn"
            onClick={() => onTabChange(tab)}
            aria-current={activeTab === tab ? "page" : undefined}
            style={{
              background: activeTab === tab ? "var(--primary)" : "transparent",
              border: "1px solid",
              borderColor: activeTab === tab ? "var(--primary)" : "var(--border)",
              color: activeTab === tab ? "white" : "var(--muted)",
              padding: "4px 14px",
              borderRadius: "6px",
              cursor: "pointer",
              fontFamily: "'Righteous', cursive",
              fontSize: "12px",
              letterSpacing: "0.5px",
              textTransform: "capitalize",
            }}
          >
            {tab === "triage" && songCount > 0 ? `triage (${songCount})` : tab}
          </button>
        ))}
      </div>
    </header>
  );
}
