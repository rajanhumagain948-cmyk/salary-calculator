import type { CSSProperties, ReactNode } from "react";

export const panelStyle: CSSProperties = {
  padding: 17,
  border: "1px solid rgba(148,180,216,.13)",
  borderRadius: 15,
  background: "rgba(12,25,43,.66)",
};

export const buttonStyle: CSSProperties = {
  height: 39,
  padding: "0 12px",
  border: "1px solid rgba(148,180,216,.14)",
  borderRadius: 10,
  color: "#b8c8d8",
  background: "rgba(255,255,255,.025)",
  cursor: "pointer",
  fontSize: 11,
  fontWeight: 700,
};

export const primaryButtonStyle: CSSProperties = {
  ...buttonStyle,
  color: "#fff",
  border: "1px solid rgba(109,124,255,.6)",
  background: "linear-gradient(135deg,#6d7cff,#5b8cff)",
};

export const dangerButtonStyle: CSSProperties = {
  ...buttonStyle,
  color: "#ff9aa6",
  border: "1px solid rgba(255,107,122,.35)",
};

export const inputStyle: CSSProperties = {
  width: "100%",
  height: 36,
  padding: "0 10px",
};

export const labelStyle: CSSProperties = {
  display: "block",
  marginBottom: 5,
  color: "#8298ae",
  fontSize: 10,
  fontWeight: 700,
};

export function PageHeader({
  eyebrow,
  title,
  description,
  accent = "#8390ff",
  actions,
}: {
  eyebrow: string;
  title: string;
  description: string;
  accent?: string;
  actions?: ReactNode;
}) {
  return (
    <header
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "flex-end",
        gap: 20,
        flexWrap: "wrap",
        marginBottom: 25,
      }}
    >
      <div>
        <div style={{ color: accent, fontSize: 11, fontWeight: 800, letterSpacing: ".12em" }}>{eyebrow}</div>
        <h1 style={{ margin: "7px 0 5px", fontSize: 30 }}>{title}</h1>
        <p style={{ margin: 0, color: "#8298ae", fontSize: 12 }}>{description}</p>
      </div>
      {actions && <div style={{ display: "flex", gap: 7, flexWrap: "wrap" }}>{actions}</div>}
    </header>
  );
}

export function MonthPicker({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const move = (diff: number) => {
    const [y, m] = value.split("-").map(Number);
    const d = new Date(y, m - 1 + diff, 1);
    onChange(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  };
  return (
    <>
      <button onClick={() => move(-1)} style={buttonStyle}>← 前月</button>
      <button onClick={() => move(1)} style={buttonStyle}>次月 →</button>
      <input type="month" value={value} onChange={(e) => e.target.value && onChange(e.target.value)} style={{ height: 39, padding: "0 10px" }} />
    </>
  );
}

export function Notice({ kind, children }: { kind: "error" | "success" | "warning" | "info"; children: ReactNode }) {
  const colors = {
    error: ["#ff9aa6", "rgba(255,107,122,.2)", "rgba(255,107,122,.06)"],
    success: ["#7ff0c4", "rgba(69,224,168,.2)", "rgba(69,224,168,.06)"],
    warning: ["#ffd88a", "rgba(255,196,87,.22)", "rgba(255,196,87,.06)"],
    info: ["#b8c8ff", "rgba(109,124,255,.22)", "rgba(109,124,255,.06)"],
  }[kind];
  return (
    <div
      style={{
        marginBottom: 12,
        padding: "10px 12px",
        color: colors[0],
        border: `1px solid ${colors[1]}`,
        borderRadius: 10,
        background: colors[2],
        fontSize: 12,
        lineHeight: 1.7,
        whiteSpace: "pre-wrap",
      }}
    >
      {children}
    </div>
  );
}

export function Stat({ title, value, sub, tone }: { title: string; value: string; sub?: string; tone?: "ok" | "warning" | "over" }) {
  const color = tone === "over" ? "#ff8f9c" : tone === "warning" ? "#ffd88a" : "#fff";
  return (
    <div style={panelStyle}>
      <span style={{ color: "#8298ae", fontSize: 10 }}>{title}</span>
      <strong style={{ display: "block", marginTop: 7, fontSize: 20, color }}>{value}</strong>
      {sub && <small style={{ color: "#71879d", fontSize: 10 }}>{sub}</small>}
    </div>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "ok" | "warning" | "over" | "accent" }) {
  const map = {
    neutral: ["#b8c8d8", "rgba(148,180,216,.12)"],
    ok: ["#7ff0c4", "rgba(69,224,168,.12)"],
    warning: ["#ffd88a", "rgba(255,196,87,.14)"],
    over: ["#ff9aa6", "rgba(255,107,122,.14)"],
    accent: ["#c4cbff", "rgba(109,124,255,.18)"],
  }[tone];
  return (
    <span style={{ display: "inline-block", padding: "3px 8px", borderRadius: 999, fontSize: 10, fontWeight: 800, color: map[0], background: map[1] }}>
      {children}
    </span>
  );
}

export function Row({ label, value, strong }: { label: string; value: ReactNode; strong?: boolean }) {
  return (
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        gap: 12,
        padding: "8px 0",
        borderBottom: "1px solid rgba(148,180,216,.08)",
        fontSize: strong ? 14 : 12,
        fontWeight: strong ? 800 : 500,
      }}
    >
      <span style={{ color: strong ? "#fff" : "#a9bacb" }}>{label}</span>
      <span>{value}</span>
    </div>
  );
}
