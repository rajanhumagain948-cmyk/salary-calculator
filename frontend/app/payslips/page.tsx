"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/auth/AuthGuard";
import { Notice, PageHeader, Row, buttonStyle, panelStyle, primaryButtonStyle } from "@/components/ui";
import { API_BASE, apiFetch, errorMessage, yen } from "@/lib/api";

type Slip = { year_month: string; gross_pay: string; net_pay: string };
type Detail = { payments: Record<string, string>; deductions: Record<string, string>; gross_pay: string; total_deductions: string; net_pay: string };
type Me = { employee_id: string };

export default function PayslipsPage() {
  const [me, setMe] = useState<Me | null>(null);
  const [slips, setSlips] = useState<Slip[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([apiFetch<Me>("/me"), apiFetch<Slip[]>("/my/payslips")])
      .then(([m, s]) => {
        setMe(m);
        setSlips(s);
        if (s.length) setSelected(s[0].year_month);
      })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  useEffect(() => {
    if (!selected || !me) return;
    apiFetch<Detail>(`/payroll/${selected}/${encodeURIComponent(me.employee_id)}`)
      .then(setDetail)
      .catch((e) => setError(errorMessage(e)));
  }, [selected, me]);

  return (
    <AuthGuard allow={["employee"]}>
      <main style={{ maxWidth: 1000, margin: "0 auto", padding: "30px 20px 50px" }}>
        <PageHeader eyebrow="従業員側" accent="#45e0a8" title="給与明細" description="確定済みの給与明細を確認・PDFで保存できます。" />
        {error && <Notice kind="error">{error}</Notice>}
        {slips.length === 0 ? (
          <div style={{ ...panelStyle, textAlign: "center", color: "#8298ae", padding: 40 }}>まだ確定した給与明細はありません。</div>
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "240px minmax(0,1fr)", gap: 16, alignItems: "start" }}>
            <div style={panelStyle}>
              {slips.map((s) => (
                <button
                  key={s.year_month}
                  onClick={() => setSelected(s.year_month)}
                  style={{ ...(s.year_month === selected ? primaryButtonStyle : buttonStyle), width: "100%", height: "auto", padding: 10, marginBottom: 6, textAlign: "left" }}
                >
                  <strong style={{ display: "block", fontSize: 13 }}>{s.year_month.replace("-", "年")}月分</strong>
                  <small>差引 {yen(s.net_pay)}</small>
                </button>
              ))}
            </div>
            {detail && selected && me && (
              <div style={panelStyle}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                  <h2 style={{ margin: 0, fontSize: 16 }}>{selected.replace("-", "年")}月分</h2>
                  <a href={`${API_BASE}/payroll/${selected}/${encodeURIComponent(me.employee_id)}/payslip.pdf`} target="_blank" rel="noreferrer" style={{ ...primaryButtonStyle, display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
                    PDFを開く
                  </a>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                  <div>
                    <h3 style={{ fontSize: 12, color: "#8298ae" }}>支給</h3>
                    {Object.entries(detail.payments).map(([k, v]) => <Row key={k} label={k} value={yen(v)} />)}
                    <Row label="総支給額" value={yen(detail.gross_pay)} strong />
                  </div>
                  <div>
                    <h3 style={{ fontSize: 12, color: "#8298ae" }}>控除</h3>
                    {Object.entries(detail.deductions).map(([k, v]) => <Row key={k} label={k} value={yen(v)} />)}
                    <Row label="控除合計" value={yen(detail.total_deductions)} strong />
                  </div>
                </div>
                <div style={{ marginTop: 14 }}>
                  <Row label="差引支給額" value={<span style={{ fontSize: 20 }}>{yen(detail.net_pay)}</span>} strong />
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </AuthGuard>
  );
}
