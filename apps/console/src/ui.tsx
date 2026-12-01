import { useState } from "react";

export function Badge({ tone, children }: { tone: string; children: string }) {
  return <span className={`badge tone-${tone}`}>{children}</span>;
}

export function statusTone(value: string): string {
  if (["completed", "confirmed", "safe", "clear", "approved"].includes(value)) return "safe";
  if (["running", "queued", "pending", "proposed", "open"].includes(value)) return "pending";
  if (["vulnerable", "high", "error", "blocked", "failed"].includes(value)) return "high";
  if (value === "medium") return "medium";
  if (value === "low") return "low";
  return "neutral";
}

export function IntervalBar({ label, rate, low, high }: { label: string; rate: number; low: number; high: number }) {
  const pct = (value: number) => `${Math.max(0, Math.min(100, value * 100))}%`;
  const text = `${label}: ${(rate * 100).toFixed(0)} percent vulnerable, Wilson interval ${(low * 100).toFixed(0)} to ${(high * 100).toFixed(0)} percent`;
  return (
    <div className="interval" role="img" aria-label={text}>
      <div className="interval-track">
        <span className="interval-range" style={{ left: pct(low), width: pct(Math.max(0, high - low)) }} />
        <span className="interval-mark" style={{ left: pct(rate) }} />
      </div>
      <span className="interval-caption">{(rate * 100).toFixed(0)}% · {(low * 100).toFixed(0)}–{(high * 100).toFixed(0)}</span>
    </div>
  );
}

export function CopyValue({ label, value }: { label: string; value: string }) {
  const [note, setNote] = useState("");
  return (
    <details className="secret">
      <summary>{label}</summary>
      <p>
        <code>{value}</code>
        <button
          type="button"
          className="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(value);
              setNote("Copied");
            } catch {
              setNote("Copy failed");
            }
          }}
        >
          Copy
        </button>
        {note ? <span role="status"> {note}</span> : null}
      </p>
    </details>
  );
}

export function Empty({ children }: { children: string }) {
  return <p className="empty">{children}</p>;
}
