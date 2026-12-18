"use client";

import { useCallback, useEffect, useState } from "react";
import AuthGuard from "@/components/auth/AuthGuard";
import { Badge, Notice, PageHeader, Stat, inputStyle, labelStyle, panelStyle, primaryButtonStyle } from "@/components/ui";
import { apiFetch, errorMessage, formData } from "@/lib/api";

type Summary = {
  granted_days: number;
  used_days: number;
  remaining_days: number;
  pending_days: number;
  next_grant_date: string | null;
  note: string;
};

type LeaveRequest = { request_id: number; leave_date: string; reason: string; status: "申請中" | "承認" | "却下" };

const tone = (s: LeaveRequest["status"]) => (s === "承認" ? "ok" : s === "却下" ? "over" : "warning");

export default function MyLeavePage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [leaveDate, setLeaveDate] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ summary: Summary | null; requests: LeaveRequest[] }>("/leave/mine");
      setSummary(data.summary);
      setRequests(data.requests);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function submit() {
    setError("");
    setMessage("");
    if (!leaveDate) {
      setError("日付を選んでください。");
      return;
    }
    try {
      await apiFetch("/leave", { method: "POST", body: formData({ leave_date: leaveDate, reason }) });
      setMessage(`${leaveDate} の有給休暇を申請しました。`);
      setLeaveDate("");
      setReason("");
      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <AuthGuard allow={["employee"]}>
      <main style={{ maxWidth: 900, margin: "0 auto", padding: "30px 20px 50px" }}>
        <PageHeader eyebrow="従業員側" accent="#45e0a8" title="有給休暇" description="残日数の確認と、有給休暇の申請ができます。" />
        {error && <Notice kind="error">{error}</Notice>}
        {message && <Notice kind="success">{message}</Notice>}
        {summary && (
          <>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 10, marginBottom: 6 }}>
              <Stat title="残日数（目安）" value={`${summary.remaining_days}日`} />
              <Stat title="有効な付与日数" value={`${summary.granted_days}日`} />
              <Stat title="取得済み" value={`${summary.used_days}日`} />
              <Stat title="次回の付与日" value={summary.next_grant_date ?? "—"} />
            </div>
            <p style={{ color: "#71879d", fontSize: 10, margin: "0 0 14px" }}>{summary.note}</p>
          </>
        )}
        <div style={{ ...panelStyle, marginBottom: 14 }}>
          <h2 style={{ margin: "0 0 10px", fontSize: 14 }}>申請する</h2>
          <div style={{ display: "grid", gridTemplateColumns: "180px 1fr auto", gap: 10, alignItems: "end" }}>
            <div>
              <label style={labelStyle}>日付</label>
              <input type="date" value={leaveDate} onChange={(e) => setLeaveDate(e.target.value)} style={inputStyle} />
            </div>
            <div>
              <label style={labelStyle}>理由（任意）</label>
              <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="私用のため" style={inputStyle} />
            </div>
            <button onClick={submit} style={primaryButtonStyle}>申請</button>
          </div>
        </div>
        <div style={panelStyle}>
          <h2 style={{ margin: "0 0 10px", fontSize: 14 }}>申請履歴</h2>
          {requests.length === 0 && <p style={{ color: "#8298ae", margin: 0 }}>まだ申請はありません。</p>}
          {requests.map((r) => (
            <div key={r.request_id} style={{ display: "flex", justifyContent: "space-between", padding: "9px 2px", borderBottom: "1px solid rgba(148,180,216,.08)", fontSize: 12 }}>
              <span><strong>{r.leave_date}</strong>　<span style={{ color: "#a9bacb" }}>{r.reason}</span></span>
              <Badge tone={tone(r.status)}>{r.status}</Badge>
            </div>
          ))}
        </div>
      </main>
    </AuthGuard>
  );
}
