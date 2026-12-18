"use client";

import { useCallback, useEffect, useState } from "react";
import AuthGuard from "@/components/auth/AuthGuard";
import { Badge, Notice, PageHeader, buttonStyle, dangerButtonStyle, panelStyle, primaryButtonStyle } from "@/components/ui";
import { apiFetch, errorMessage, formData } from "@/lib/api";

type LeaveRequest = {
  request_id: number;
  employee_id: string;
  employee_name: string;
  leave_date: string;
  reason: string;
  status: "申請中" | "承認" | "却下";
  created_at: string | null;
};

const FILTERS = ["申請中", "承認", "却下", "すべて"] as const;

function statusTone(status: LeaveRequest["status"]) {
  return status === "承認" ? "ok" : status === "却下" ? "over" : "warning";
}

export default function LeaveAdminPage() {
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("申請中");
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const query = filter === "すべて" ? "" : `?status=${encodeURIComponent(filter)}`;
      setRequests(await apiFetch<LeaveRequest[]>(`/leave${query}`));
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  async function decide(request: LeaveRequest, status: "承認" | "却下") {
    setError("");
    try {
      await apiFetch(`/leave/${request.request_id}/status`, { method: "POST", body: formData({ status }) });
      setMessage(`${request.employee_name}さんの ${request.leave_date} の申請を${status}しました。`);
      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <AuthGuard allow={["admin"]}>
      <main style={{ maxWidth: 1000, margin: "0 auto", padding: "30px 20px 50px" }}>
        <PageHeader
          eyebrow="会社側"
          title="有給管理"
          description="従業員からの有給休暇の申請を承認・却下します。"
          actions={FILTERS.map((f) => (
            <button key={f} onClick={() => setFilter(f)} style={f === filter ? primaryButtonStyle : buttonStyle}>{f}</button>
          ))}
        />
        {error && <Notice kind="error">{error}</Notice>}
        {message && <Notice kind="success">{message}</Notice>}
        <div style={panelStyle}>
          {requests.length === 0 ? (
            <p style={{ color: "#8298ae", textAlign: "center", padding: 30, margin: 0 }}>該当する申請はありません。</p>
          ) : (
            requests.map((r) => (
              <div key={r.request_id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, padding: "12px 4px", borderBottom: "1px solid rgba(148,180,216,.08)" }}>
                <div>
                  <strong>{r.leave_date}</strong>　{r.employee_name} <small style={{ color: "#71879d" }}>{r.employee_id}</small>
                  <div style={{ color: "#a9bacb", fontSize: 11, marginTop: 3 }}>{r.reason || "（理由なし）"}</div>
                </div>
                <div style={{ display: "flex", gap: 7, alignItems: "center" }}>
                  <Badge tone={statusTone(r.status)}>{r.status}</Badge>
                  {r.status === "申請中" && (
                    <>
                      <button onClick={() => decide(r, "承認")} style={primaryButtonStyle}>承認</button>
                      <button onClick={() => decide(r, "却下")} style={dangerButtonStyle}>却下</button>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </main>
    </AuthGuard>
  );
}
