import type { Sensitivity } from "../../lib/types";

interface SensitivityControlProps {
  value: Sensitivity;
  onChange: (value: Sensitivity) => void;
  disabled: boolean;
}

const OPTIONS: Sensitivity[] = ["low", "medium", "high"];

export default function SensitivityControl({
  value,
  onChange,
  disabled,
}: SensitivityControlProps) {
  return (
    <div style={{ display: "flex", gap: "2px" }}>
      {OPTIONS.map((opt) => (
        <button
          key={opt}
          onClick={() => onChange(opt)}
          disabled={disabled}
          aria-pressed={value === opt}
          style={{
            background: value === opt ? "var(--primary)" : "var(--surface)",
            border: "1px solid",
            borderColor: value === opt ? "var(--primary)" : "var(--border)",
            color: value === opt ? "white" : "var(--muted)",
            padding: "4px 14px",
            cursor: disabled ? "default" : "pointer",
            fontFamily: "'Poppins', sans-serif",
            fontSize: "11px",
            fontWeight: 500,
            textTransform: "capitalize",
            borderRadius:
              opt === "low"
                ? "6px 0 0 6px"
                : opt === "high"
                  ? "0 6px 6px 0"
                  : "0",
            opacity: disabled ? 0.5 : 1,
          }}
        >
          {opt}
        </button>
      ))}
    </div>
  );
}
