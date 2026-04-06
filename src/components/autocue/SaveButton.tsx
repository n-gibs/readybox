import { useState, useCallback } from "react";

type SaveState = "idle" | "saving" | "success" | "error";

interface SaveButtonProps {
  onSave: () => Promise<{ ok: boolean; error?: string }>;
  disabled: boolean;
}

export default function SaveButton({ onSave, disabled }: SaveButtonProps) {
  const [state, setState] = useState<SaveState>("idle");
  const [errorMsg, setErrorMsg] = useState("");

  const handleClick = useCallback(async () => {
    if (state === "saving" || disabled) return;
    setState("saving");
    setErrorMsg("");

    const result = await onSave();

    if (result.ok) {
      setState("success");
      setTimeout(() => setState("idle"), 2000);
    } else {
      setState("error");
      setErrorMsg(result.error ?? "Failed to save");
      setTimeout(() => setState("idle"), 4000);
    }
  }, [onSave, state, disabled]);

  const bgColor =
    state === "success"
      ? "var(--success)"
      : state === "error"
        ? "var(--danger)"
        : "var(--action)";

  const label =
    state === "saving"
      ? "Saving..."
      : state === "success"
        ? "Saved!"
        : state === "error"
          ? errorMsg
          : "Save to Rekordbox";

  return (
    <button
      onClick={handleClick}
      disabled={disabled || state === "saving"}
      style={{
        background: bgColor,
        border: state === "error" ? "1px solid var(--danger)" : "none",
        color: "white",
        padding: "10px 24px",
        borderRadius: "8px",
        cursor: disabled || state === "saving" ? "default" : "pointer",
        fontFamily: "'Poppins', sans-serif",
        fontSize: "14px",
        fontWeight: 500,
        opacity: disabled ? 0.5 : 1,
        transition: "background 0.2s",
        width: "100%",
      }}
    >
      {label}
    </button>
  );
}
