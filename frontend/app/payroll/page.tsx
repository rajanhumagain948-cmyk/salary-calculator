"use client";

import { useCallback, useEffect, useState } from "react";
import AuthGuard from "@/components/auth/AuthGuard";
import {
  Badge,
  MonthPicker,
  Notice,
  PageHeader,
  Row,
  Stat,
  buttonStyle,
  dangerButtonStyle,
  inputStyle,
  labelStyle,
  panelStyle,
  primaryButtonStyle,
} from "@/components/ui";
import { API_BASE, ApiError, apiFetch, currentYearMonth, errorMessage, formData, hours, yen } from "@/lib/api";

type Status = "未計算" | "計算済" | "確定";

type MonthItem = {
  employee_id: string;
  name: string;
  status: Status;
  gross_pay: string | null;
  net_pay: string | null;
};

type PayrollResult = {
  employee_id: string;
  employee_name: string;
  year_month: string;
  finalized: boolean;
  time: {
    regular_minutes: number;
    overtime_minutes: number;
    night_minutes: number;
    holiday_minutes: number;
    overtime_over_60_minutes: number;
  };
  payments: Record<string, string>;
  deductions: Record<string, string>;
  gross_pay: string;
  total_deductions: string;
  net_pay: string;
  warnings: string[];
  blocking_issues: string[];
  notes: string[];
};

type Terms = {
  standard_daily_minutes: number;
  standard_weekly_minutes: number;
  monthly_hourly_divisor: string;
  overtime_method: "実残業時間方式" | "固定残業代方式";
  fixed_overtime_amount: string;
  fixed_overtime_minutes: number;
};

type Inputs = {
  allowances: { name: string; amount: string; taxable: boolean }[];
  deductions: { name: string; amount: string }[];
  transport: { method: "なし" | "月額固定" | "日額" | "実費"; unit_amount: string; attendance_days: number; taxable: boolean };
};

const ALLOWANCE_NAMES = ["住宅手当", "資格手当", "スキル手当", "役職手当", "家族手当", "食事手当", "皆勤手当", "精勤手当", "その他"];
const DEDUCTION_NAMES = ["社宅本人負担", "組合費", "食事代", "その他"];

function statusTone(status: Status) {
  return status === "確定" ? "ok" : status === "計算済" ? "accent" : "neutral";
}

export default function PayrollPage() {
  const [yearMonth, setYearMonth] = useState(currentYearMonth());
  const [items, setItems] = useState<MonthItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [result, setResult] = useState<PayrollResult | null>(null);
  const [terms, setTerms] = useState<Terms | null>(null);
  const [inputs, setInputs] = useState<Inputs | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const loadMonth = useCallback(async () => {
    try {
      setItems(await apiFetch<MonthItem[]>(`/payroll/${yearMonth}`));
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [yearMonth]);

  const loadEmployee = useCallback(
    async (employeeId: string) => {
      setError("");
      try {
        const [t, i] = await Promise.all([
          apiFetch<Terms>(`/employees/${encodeURIComponent(employeeId)}/terms`),
          apiFetch<Inputs>(`/payroll/${yearMonth}/${encodeURIComponent(employeeId)}/inputs`),
        ]);
        setTerms(t);
        setInputs(i);
      } catch (e) {
        setError(errorMessage(e));
      }
      try {
        setResult(await apiFetch<PayrollResult>(`/payroll/${yearMonth}/${encodeURIComponent(employeeId)}`));
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) setResult(null);
        else setError(errorMessage(e));
      }
    },
    [yearMonth]
  );

  useEffect(() => {
    setMessage("");
    loadMonth();
  }, [loadMonth]);

  useEffect(() => {
    if (selectedId) loadEmployee(selectedId);
  }, [selectedId, loadEmployee]);

  const selected = items.find((item) => item.employee_id === selectedId) ?? null;
  const finalized = selected?.status === "確定";

  async function run(action: () => Promise<void>, success: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
      setMessage(success);
      await loadMonth();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const path = selectedId ? `/payroll/${yearMonth}/${encodeURIComponent(selectedId)}` : "";

  const calculate = () =>
    run(async () => {
      await saveInputsSilently();
      setResult(await apiFetch<PayrollResult>(`${path}/calculate`, { method: "POST" }));
    }, "計算しました。内容を確認して問題なければ確定してください。");

  const finalize = () =>
    run(async () => {
      setResult(await apiFetch<PayrollResult>(`${path}/finalize`, { method: "POST" }));
    }, "給与を確定しました。従業員が給与明細を見られるようになりました。");

  const unfinalize = () => {
    if (!window.confirm("確定を取り消しますか？ 従業員の給与明細は見られなくなります。")) return;
    return run(async () => {
      await apiFetch(`${path}/unfinalize`, { method: "POST" });
      await loadEmployee(selectedId!);
    }, "確定を取り消しました。");
  };

  async function saveInputsSilently() {
    if (!inputs || finalized) return;
    await apiFetch(`${path}/inputs`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(inputs),
    });
  }

  const saveTerms = () =>
    run(async () => {
      if (!terms || !selectedId) return;
      await apiFetch(`/employees/${encodeURIComponent(selectedId)}/terms`, {
        method: "PUT",
        body: formData({ ...terms }),
      });
    }, "雇用条件を保存しました。");

  return (
    <AuthGuard allow={["admin"]}>
      <main style={{ maxWidth: 1250, margin: "0 auto", padding: "30px 20px 50px" }}>
        <PageHeader
          eyebrow="会社側"
          title="給与計算"
          description="勤怠と月次の手当・控除から給与を計算し、確定すると従業員が給与明細を見られます。"
          actions={
            <>
              <MonthPicker value={yearMonth} onChange={(v) => { setYearMonth(v); setResult(null); }} />
              <a href={`${API_BASE}/payroll/${yearMonth}/ledger.csv`} style={{ ...buttonStyle, display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
                給与台帳CSV
              </a>
            </>
          }
        />

        {error && <Notice kind="error">{error}</Notice>}
        {message && <Notice kind="success">{message}</Notice>}

        <div style={{ display: "grid", gridTemplateColumns: "300px minmax(0, 1fr)", gap: 18, alignItems: "start" }}>
          <section style={panelStyle}>
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>従業員</h2>
            <div style={{ display: "flex", gap: 6, marginBottom: 10, flexWrap: "wrap" }}>
              {(["確定", "計算済", "未計算"] as Status[]).map((s) => (
                <Badge key={s} tone={statusTone(s)}>
                  {s} {items.filter((i) => i.status === s).length}
                </Badge>
              ))}
            </div>
            {items.map((item) => {
              const active = item.employee_id === selectedId;
              return (
                <button
                  key={item.employee_id}
                  onClick={() => { setSelectedId(item.employee_id); setMessage(""); }}
                  style={{
                    width: "100%",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 8,
                    padding: 10,
                    marginBottom: 6,
                    textAlign: "left",
                    color: "#fff",
                    border: active ? "1px solid rgba(109,124,255,.45)" : "1px solid rgba(148,180,216,.10)",
                    borderRadius: 10,
                    background: active ? "rgba(109,124,255,.15)" : "rgba(8,19,33,.5)",
                    cursor: "pointer",
                  }}
                >
                  <span style={{ minWidth: 0 }}>
                    <strong style={{ display: "block", fontSize: 12 }}>{item.name}</strong>
                    <small style={{ color: "#71879d" }}>
                      {item.employee_id} {item.net_pay ? `・差引 ${yen(item.net_pay)}` : ""}
                    </small>
                  </span>
                  <Badge tone={statusTone(item.status)}>{item.status}</Badge>
                </button>
              );
            })}
          </section>

          <section>
            {!selected ? (
              <div style={{ ...panelStyle, minHeight: 350, display: "grid", placeItems: "center", textAlign: "center", color: "#8298ae" }}>
                <div>
                  <div style={{ fontSize: 28, marginBottom: 10 }}>¥</div>
                  <strong>従業員を選択してください</strong>
                  <p style={{ fontSize: 11 }}>左の一覧から給与を計算する従業員を選びます。</p>
                </div>
              </div>
            ) : (
              <>
                <div style={{ ...panelStyle, marginBottom: 13, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
                  <div>
                    <div style={{ fontSize: 18, fontWeight: 800 }}>
                      {selected.name} <Badge tone={statusTone(selected.status)}>{selected.status}</Badge>
                    </div>
                    <small style={{ color: "#71879d" }}>{selected.employee_id}・{yearMonth}</small>
                  </div>
                  <div style={{ display: "flex", gap: 7, flexWrap: "wrap" }}>
                    {!finalized && (
                      <>
                        <button disabled={busy} onClick={calculate} style={buttonStyle}>計算する</button>
                        <button disabled={busy || !result} onClick={finalize} style={primaryButtonStyle}>確定する</button>
                      </>
                    )}
                    {finalized && (
                      <>
                        <a href={`${API_BASE}${path}/payslip.pdf`} target="_blank" rel="noreferrer" style={{ ...primaryButtonStyle, display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
                          給与明細PDF
                        </a>
                        <button disabled={busy} onClick={unfinalize} style={dangerButtonStyle}>確定を取り消す</button>
                      </>
                    )}
                  </div>
                </div>

                {result && <ResultView result={result} />}

                <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 13, marginTop: 13 }}>
                  {inputs && <InputsEditor inputs={inputs} onChange={setInputs} disabled={finalized} />}
                  {terms && <TermsEditor terms={terms} onChange={setTerms} onSave={saveTerms} disabled={busy} />}
                </div>
              </>
            )}
          </section>
        </div>
      </main>
    </AuthGuard>
  );
}

function ResultView({ result }: { result: PayrollResult }) {
  const t = result.time;
  return (
    <>
      {result.blocking_issues.map((m) => (
        <Notice key={m} kind="error">確定できません: {m}</Notice>
      ))}
      {result.warnings.map((m) => (
        <Notice key={m} kind="warning">{m}</Notice>
      ))}
      {result.notes.map((m) => (
        <Notice key={m} kind="info">{m}</Notice>
      ))}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 10, marginBottom: 13 }}>
        <Stat title="所定内" value={hours(t.regular_minutes)} />
        <Stat title="時間外" value={hours(t.overtime_minutes)} tone={t.overtime_minutes >= 45 * 60 ? "over" : t.overtime_minutes >= 36 * 60 ? "warning" : undefined} sub={t.overtime_over_60_minutes ? `うち60時間超 ${hours(t.overtime_over_60_minutes)}` : undefined} />
        <Stat title="深夜" value={hours(t.night_minutes)} />
        <Stat title="休日" value={hours(t.holiday_minutes)} />
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 13 }}>
        <div style={panelStyle}>
          <h3 style={{ margin: "0 0 8px", fontSize: 13 }}>支給</h3>
          {Object.entries(result.payments).map(([k, v]) => <Row key={k} label={k} value={yen(v)} />)}
          <Row label="総支給額" value={yen(result.gross_pay)} strong />
        </div>
        <div style={panelStyle}>
          <h3 style={{ margin: "0 0 8px", fontSize: 13 }}>控除</h3>
          {Object.entries(result.deductions).map(([k, v]) => <Row key={k} label={k} value={yen(v)} />)}
          <Row label="控除合計" value={yen(result.total_deductions)} strong />
        </div>
      </div>
      <div style={{ ...panelStyle, marginTop: 13, display: "flex", justifyContent: "space-between", alignItems: "center", background: "linear-gradient(135deg, rgba(109,124,255,.22), rgba(69,224,168,.10))" }}>
        <strong>差引支給額</strong>
        <strong style={{ fontSize: 26 }}>{yen(result.net_pay)}</strong>
      </div>
    </>
  );
}

function InputsEditor({ inputs, onChange, disabled }: { inputs: Inputs; onChange: (v: Inputs) => void; disabled: boolean }) {
  const set = (patch: Partial<Inputs>) => onChange({ ...inputs, ...patch });
  return (
    <div style={panelStyle}>
      <h3 style={{ margin: "0 0 4px", fontSize: 13 }}>今月の手当・控除・交通費</h3>
      <p style={{ margin: "0 0 10px", color: "#71879d", fontSize: 10 }}>「計算する」を押すと保存してから計算します。</p>

      <label style={labelStyle}>手当</label>
      {inputs.allowances.map((a, index) => (
        <div key={index} style={{ display: "grid", gridTemplateColumns: "1fr 110px 70px 30px", gap: 6, marginBottom: 6 }}>
          <select disabled={disabled} value={a.name} onChange={(e) => set({ allowances: inputs.allowances.map((x, i) => (i === index ? { ...x, name: e.target.value } : x)) })} style={inputStyle}>
            {ALLOWANCE_NAMES.map((n) => <option key={n}>{n}</option>)}
          </select>
          <input disabled={disabled} inputMode="numeric" value={a.amount} onChange={(e) => set({ allowances: inputs.allowances.map((x, i) => (i === index ? { ...x, amount: e.target.value } : x)) })} style={inputStyle} />
          <label style={{ fontSize: 10, color: "#a9bacb", display: "flex", alignItems: "center", gap: 4 }}>
            <input disabled={disabled} type="checkbox" checked={a.taxable} onChange={(e) => set({ allowances: inputs.allowances.map((x, i) => (i === index ? { ...x, taxable: e.target.checked } : x)) })} />課税
          </label>
          <button disabled={disabled} onClick={() => set({ allowances: inputs.allowances.filter((_, i) => i !== index) })} style={{ ...buttonStyle, height: 36, padding: 0 }}>×</button>
        </div>
      ))}
      {!disabled && <button onClick={() => set({ allowances: [...inputs.allowances, { name: "資格手当", amount: "0", taxable: true }] })} style={{ ...buttonStyle, height: 30, marginBottom: 12 }}>＋ 手当を追加</button>}

      <label style={labelStyle}>その他の控除</label>
      {inputs.deductions.map((d, index) => (
        <div key={index} style={{ display: "grid", gridTemplateColumns: "1fr 110px 30px", gap: 6, marginBottom: 6 }}>
          <select disabled={disabled} value={d.name} onChange={(e) => set({ deductions: inputs.deductions.map((x, i) => (i === index ? { ...x, name: e.target.value } : x)) })} style={inputStyle}>
            {DEDUCTION_NAMES.map((n) => <option key={n}>{n}</option>)}
          </select>
          <input disabled={disabled} inputMode="numeric" value={d.amount} onChange={(e) => set({ deductions: inputs.deductions.map((x, i) => (i === index ? { ...x, amount: e.target.value } : x)) })} style={inputStyle} />
          <button disabled={disabled} onClick={() => set({ deductions: inputs.deductions.filter((_, i) => i !== index) })} style={{ ...buttonStyle, height: 36, padding: 0 }}>×</button>
        </div>
      ))}
      {!disabled && <button onClick={() => set({ deductions: [...inputs.deductions, { name: "組合費", amount: "0" }] })} style={{ ...buttonStyle, height: 30, marginBottom: 12 }}>＋ 控除を追加</button>}

      <label style={labelStyle}>交通費</label>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 80px", gap: 6 }}>
        <select disabled={disabled} value={inputs.transport.method} onChange={(e) => set({ transport: { ...inputs.transport, method: e.target.value as Inputs["transport"]["method"] } })} style={inputStyle}>
          {["なし", "月額固定", "日額", "実費"].map((n) => <option key={n}>{n}</option>)}
        </select>
        <input disabled={disabled || inputs.transport.method === "なし"} inputMode="numeric" placeholder="金額" value={inputs.transport.unit_amount} onChange={(e) => set({ transport: { ...inputs.transport, unit_amount: e.target.value } })} style={inputStyle} />
        <input disabled={disabled || inputs.transport.method !== "日額"} type="number" min={0} placeholder="日数" value={inputs.transport.attendance_days} onChange={(e) => set({ transport: { ...inputs.transport, attendance_days: Number(e.target.value) } })} style={inputStyle} />
      </div>
    </div>
  );
}

function TermsEditor({ terms, onChange, onSave, disabled }: { terms: Terms; onChange: (v: Terms) => void; onSave: () => void; disabled: boolean }) {
  const fixed = terms.overtime_method === "固定残業代方式";
  return (
    <div style={panelStyle}>
      <h3 style={{ margin: "0 0 4px", fontSize: 13 }}>雇用条件</h3>
      <p style={{ margin: "0 0 10px", color: "#71879d", fontSize: 10 }}>月給者の時間単価は「月給 ÷ 月平均所定労働時間」で計算します。</p>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <div>
          <label style={labelStyle}>月平均所定労働時間（時間）</label>
          <input inputMode="decimal" value={terms.monthly_hourly_divisor} onChange={(e) => onChange({ ...terms, monthly_hourly_divisor: e.target.value })} style={inputStyle} />
        </div>
        <div>
          <label style={labelStyle}>残業代の方式</label>
          <select value={terms.overtime_method} onChange={(e) => onChange({ ...terms, overtime_method: e.target.value as Terms["overtime_method"] })} style={inputStyle}>
            <option>実残業時間方式</option>
            <option>固定残業代方式</option>
          </select>
        </div>
        <div>
          <label style={labelStyle}>1日の所定労働（分）</label>
          <input type="number" value={terms.standard_daily_minutes} onChange={(e) => onChange({ ...terms, standard_daily_minutes: Number(e.target.value) })} style={inputStyle} />
        </div>
        <div>
          <label style={labelStyle}>1週の所定労働（分）</label>
          <input type="number" value={terms.standard_weekly_minutes} onChange={(e) => onChange({ ...terms, standard_weekly_minutes: Number(e.target.value) })} style={inputStyle} />
        </div>
        {fixed && (
          <>
            <div>
              <label style={labelStyle}>固定残業代（円）</label>
              <input inputMode="numeric" value={terms.fixed_overtime_amount} onChange={(e) => onChange({ ...terms, fixed_overtime_amount: e.target.value })} style={inputStyle} />
            </div>
            <div>
              <label style={labelStyle}>固定残業時間（分）</label>
              <input type="number" value={terms.fixed_overtime_minutes} onChange={(e) => onChange({ ...terms, fixed_overtime_minutes: Number(e.target.value) })} style={inputStyle} />
            </div>
          </>
        )}
      </div>
      <button disabled={disabled} onClick={onSave} style={{ ...buttonStyle, marginTop: 12 }}>雇用条件を保存</button>
    </div>
  );
}
