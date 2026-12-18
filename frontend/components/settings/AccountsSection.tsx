"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge, Notice, buttonStyle, inputStyle, labelStyle, panelStyle, primaryButtonStyle } from "@/components/ui";
import { apiFetch, errorMessage, formData } from "@/lib/api";

type Account = { username: string; role: "admin" | "employee"; employee_id: string | null; active: boolean };
type EmployeeSummary = { employee_id: string; name: string };

const empty = { username: "", password: "", role: "employee" as "admin" | "employee", employee_id: "" };

/** 設定画面：ログインアカウントの作成・無効化。 */
export default function AccountsSection() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [employees, setEmployees] = useState<EmployeeSummary[]>([]);
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    try {
      const [a, e] = await Promise.all([apiFetch<Account[]>("/users"), apiFetch<EmployeeSummary[]>("/employees")]);
      setAccounts(a);
      setEmployees(e);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function save(values: Record<string, string | number>, done: string) {
    setError("");
    setMessage("");
    try {
      await apiFetch("/users", { method: "POST", body: formData(values) });
      setMessage(done);
      await load();
      return true;
    } catch (err) {
      setError(errorMessage(err));
      return false;
    }
  }

  async function create() {
    const ok = await save({ ...form, active: 1 }, `アカウント「${form.username}」を作成しました。`);
    if (ok) setForm(empty);
  }

  const name = (id: string | null) => employees.find((e) => e.employee_id === id)?.name ?? "";

  return (
    <section style={{ ...panelStyle, marginTop: 24, padding: 24 }}>
      <h2 style={{ margin: "0 0 4px", fontSize: 18 }}>ログインアカウント</h2>
      <p style={{ margin: "0 0 16px", color: "#8fa6bf", fontSize: 12 }}>従業員がマイページ（勤怠・給与明細・有給）を使うためのアカウントを作成します。</p>
      {error && <Notice kind="error">{error}</Notice>}
      {message && <Notice kind="success">{message}</Notice>}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 120px 1fr auto", gap: 8, alignItems: "end", marginBottom: 18 }}>
        <div>
          <label style={labelStyle}>ユーザー名</label>
          <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} style={inputStyle} />
        </div>
        <div>
          <label style={labelStyle}>パスワード（8文字以上）</label>
          <input type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} style={inputStyle} />
        </div>
        <div>
          <label style={labelStyle}>権限</label>
          <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as "admin" | "employee" })} style={inputStyle}>
            <option value="employee">従業員</option>
            <option value="admin">管理者</option>
          </select>
        </div>
        <div>
          <label style={labelStyle}>従業員</label>
          <select disabled={form.role === "admin"} value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} style={inputStyle}>
            <option value="">選択してください</option>
            {employees.map((e) => (
              <option key={e.employee_id} value={e.employee_id}>{e.employee_id} {e.name}</option>
            ))}
          </select>
        </div>
        <button onClick={create} style={primaryButtonStyle}>作成</button>
      </div>

      {accounts.map((a) => (
        <div key={a.username} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "9px 2px", borderTop: "1px solid rgba(148,180,216,.08)", fontSize: 12 }}>
          <span>
            <strong>{a.username}</strong>{" "}
            <Badge tone={a.role === "admin" ? "accent" : "neutral"}>{a.role === "admin" ? "管理者" : "従業員"}</Badge>{" "}
            {a.employee_id && <small style={{ color: "#71879d" }}>{a.employee_id} {name(a.employee_id)}</small>}
          </span>
          <span style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <Badge tone={a.active ? "ok" : "over"}>{a.active ? "有効" : "無効"}</Badge>
            <button
              style={{ ...buttonStyle, height: 30 }}
              onClick={() =>
                save(
                  { username: a.username, role: a.role, employee_id: a.employee_id ?? "", active: a.active ? 0 : 1 },
                  `「${a.username}」を${a.active ? "無効" : "有効"}にしました。`
                )
              }
            >
              {a.active ? "無効にする" : "有効にする"}
            </button>
          </span>
        </div>
      ))}
    </section>
  );
}
