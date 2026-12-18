"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AuthGuard from "@/components/auth/AuthGuard";
import { Badge, MonthPicker, Notice, PageHeader, Stat, panelStyle } from "@/components/ui";
import { apiFetch, currentYearMonth, errorMessage, yen } from "@/lib/api";

type Overview = {
  year_month: string;
  employee_count: number;
  leave_pending: number;
  series: { year_month: string; overtime_hours: number; work_hours: number; payroll_gross: number | null; payroll_count: number }[];
  employees: { employee_id: string; name: string; overtime_hours: number; level: "ok" | "warning" | "over"; forecast_next_hours: number | null }[];
  forecast: { year_month: string; payroll_gross: number | null; overtime_hours: number | null; method: string };
  limits: { overtime_limit_hours: number; overtime_warning_hours: number };
};

const LEVEL_LABEL = { ok: "通常", warning: "注意（36時間以上）", over: "上限超過（45時間以上）" } as const;

export default function DashboardPage() {
  const [yearMonth, setYearMonth] = useState(currentYearMonth());
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<Overview>(`/analytics/overview?year_month=${yearMonth}&months=6`)
      .then((d) => { setData(d); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  }, [yearMonth]);

  const current = data?.series[data.series.length - 1];
  const alerts = data?.employees.filter((e) => e.level !== "ok") ?? [];

  return (
    <AuthGuard allow={["admin"]}>
      <main style={{ maxWidth: 1250, margin: "0 auto", padding: "30px 20px 50px" }}>
        <PageHeader
          eyebrow="会社側"
          title="管理ダッシュボード"
          description="残業時間と人件費の推移、36協定の上限に近い従業員、翌月の見込みを確認できます。"
          actions={<MonthPicker value={yearMonth} onChange={setYearMonth} />}
        />
        {error && <Notice kind="error">{error}</Notice>}
        {data && current && (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 10, marginBottom: 14 }}>
              <Stat title="従業員" value={`${data.employee_count}人`} />
              <Stat title="今月の残業（全員）" value={`${current.overtime_hours}時間`} sub={`実働 ${current.work_hours}時間`} />
              <Stat
                title="36協定の注意・超過"
                value={`${alerts.length}人`}
                tone={alerts.some((a) => a.level === "over") ? "over" : alerts.length ? "warning" : undefined}
                sub={`上限 月${data.limits.overtime_limit_hours}時間`}
              />
              <Stat title="有給の承認待ち" value={`${data.leave_pending}件`} sub={data.leave_pending ? "有給管理で確認" : undefined} />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14, marginBottom: 14 }}>
              <div style={panelStyle}>
                <h2 style={{ margin: "0 0 2px", fontSize: 14 }}>残業時間の推移（全従業員の合計）</h2>
                <small style={{ color: "#71879d" }}>勤怠記録から集計。点線の棒は翌月の予測です。</small>
                <BarChart
                  unit="時間"
                  bars={data.series.map((s) => ({ label: s.year_month, value: s.overtime_hours }))}
                  forecast={data.forecast.overtime_hours === null ? null : { label: data.forecast.year_month, value: data.forecast.overtime_hours }}
                />
              </div>
              <div style={panelStyle}>
                <h2 style={{ margin: "0 0 2px", fontSize: 14 }}>人件費（総支給額）の推移</h2>
                <small style={{ color: "#71879d" }}>計算済み・確定済みの給与から集計。点線の棒は翌月の予測です。</small>
                <BarChart
                  unit="円"
                  bars={data.series.map((s) => ({ label: s.year_month, value: s.payroll_gross }))}
                  forecast={data.forecast.payroll_gross === null ? null : { label: data.forecast.year_month, value: data.forecast.payroll_gross }}
                />
              </div>
            </div>

            <div style={panelStyle}>
              <h2 style={{ margin: "0 0 10px", fontSize: 14 }}>従業員別の残業時間（{data.year_month}）</h2>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                <thead>
                  <tr style={{ color: "#8298ae", textAlign: "left" }}>
                    <th style={th}>氏名</th>
                    <th style={{ ...th, width: "40%" }}>今月の残業</th>
                    <th style={th}>状態</th>
                    <th style={{ ...th, textAlign: "right" }}>翌月の予測</th>
                  </tr>
                </thead>
                <tbody>
                  {data.employees.map((e) => (
                    <tr key={e.employee_id} style={{ borderTop: "1px solid rgba(148,180,216,.08)" }}>
                      <td style={td}>
                        <strong>{e.name}</strong> <small style={{ color: "#71879d" }}>{e.employee_id}</small>
                      </td>
                      <td style={td}>
                        <OvertimeMeter hours={e.overtime_hours} limit={data.limits.overtime_limit_hours} level={e.level} />
                      </td>
                      <td style={td}>
                        <Badge tone={e.level}>{e.level === "ok" ? "✓ " : "⚠ "}{LEVEL_LABEL[e.level]}</Badge>
                      </td>
                      <td style={{ ...td, textAlign: "right" }}>{e.forecast_next_hours === null ? "—" : `${e.forecast_next_hours}時間`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p style={{ margin: "10px 0 0", color: "#71879d", fontSize: 10 }}>
                予測は{data.forecast.method}です。給与の計算は<Link href="/payroll" style={{ color: "#a8b2ff" }}>給与計算</Link>から行えます。
              </p>
            </div>
          </>
        )}
      </main>
    </AuthGuard>
  );
}

const th = { padding: "6px 8px", fontSize: 10, fontWeight: 700 } as const;
const td = { padding: "9px 8px" } as const;

function OvertimeMeter({ hours, limit, level }: { hours: number; limit: number; level: "ok" | "warning" | "over" }) {
  const max = Math.max(limit * 1.5, hours);
  const fill = level === "over" ? "#ff6b7a" : level === "warning" ? "#ffc457" : "#6d7cff";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{ position: "relative", flex: 1, height: 8, borderRadius: 4, background: "rgba(148,180,216,.12)" }}>
        <div style={{ width: `${(hours / max) * 100}%`, height: "100%", borderRadius: 4, background: fill }} />
        <div title={`上限 ${limit}時間`} style={{ position: "absolute", top: -3, left: `${(limit / max) * 100}%`, width: 2, height: 14, background: "#c9d4e2" }} />
      </div>
      <span style={{ minWidth: 58, textAlign: "right" }}>{hours}時間</span>
    </div>
  );
}

function BarChart({
  bars,
  forecast,
  unit,
}: {
  bars: { label: string; value: number | null }[];
  forecast: { label: string; value: number } | null;
  unit: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const all = forecast ? [...bars, { ...forecast, isForecast: true }] : bars;
  const max = Math.max(1, ...all.map((b) => b.value ?? 0));
  const width = 520;
  const height = 210;
  const pad = { top: 16, bottom: 28, left: 8, right: 8 };
  const slot = (width - pad.left - pad.right) / all.length;
  const barWidth = Math.min(46, slot * 0.6);
  const format = (v: number) => (unit === "円" ? yen(v) : `${v}${unit}`);
  const shortLabel = (ym: string) => `${Number(ym.slice(5))}月`;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "auto", marginTop: 10 }} role="img" aria-label="月別の推移">
      {[0.5, 1].map((r) => (
        <line key={r} x1={pad.left} x2={width - pad.right} y1={pad.top + (height - pad.top - pad.bottom) * (1 - r)} y2={pad.top + (height - pad.top - pad.bottom) * (1 - r)} stroke="rgba(148,180,216,.10)" />
      ))}
      <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} stroke="rgba(148,180,216,.25)" />
      {all.map((b, i) => {
        const isForecast = "isForecast" in b;
        const value = b.value ?? 0;
        const h = ((height - pad.top - pad.bottom) * value) / max;
        const x = pad.left + slot * i + (slot - barWidth) / 2;
        const y = height - pad.bottom - h;
        const active = hover === i;
        return (
          <g key={b.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            <rect x={pad.left + slot * i} y={pad.top} width={slot} height={height - pad.top - pad.bottom} fill="transparent" />
            {b.value === null ? (
              <text x={x + barWidth / 2} y={height - pad.bottom - 6} textAnchor="middle" fontSize="10" fill="#71879d">未計算</text>
            ) : (
              <path
                d={`M${x},${y + h} V${y + Math.min(4, h)} Q${x},${y} ${x + Math.min(4, h)},${y} H${x + barWidth - Math.min(4, h)} Q${x + barWidth},${y} ${x + barWidth},${y + Math.min(4, h)} V${y + h} Z`}
                fill={isForecast ? "rgba(109,124,255,.12)" : active ? "#8c98ff" : "#6d7cff"}
                stroke={isForecast ? "#8c98ff" : "none"}
                strokeDasharray={isForecast ? "4 3" : undefined}
                strokeWidth={isForecast ? 1.5 : 0}
              />
            )}
            <text x={x + barWidth / 2} y={height - 10} textAnchor="middle" fontSize="10" fill={isForecast ? "#a8b2ff" : "#8298ae"}>
              {shortLabel(b.label)}{isForecast ? "(予測)" : ""}
            </text>
            {active && b.value !== null && (
              <g>
                <rect x={Math.min(Math.max(x + barWidth / 2 - 62, 2), width - 126)} y={Math.max(y - 30, 0)} width={124} height={22} rx={6} fill="#0b1628" stroke="rgba(148,180,216,.3)" />
                <text x={Math.min(Math.max(x + barWidth / 2, 64), width - 64)} y={Math.max(y - 15, 15)} textAnchor="middle" fontSize="11" fill="#fff">
                  {b.label} {format(value)}
                </text>
              </g>
            )}
          </g>
        );
      })}
    </svg>
  );
}
