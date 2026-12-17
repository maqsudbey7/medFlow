/** Role-aware home page: a block appears only when the server sends it (i.e. is permitted). */
import { AlertTriangle, CalendarDays, FlaskConical, Package, UsersRound, Wallet, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Badge, Ready, useGet, useMoney } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Branch } from "../lib/types";
import { Card, Empty, PageTitle, Select } from "../ui";

export type Overview = {
  today: string;
  patients?: { total: number; new_month: number };
  appointments?: {
    own_only: boolean; total: number; waiting: number; cancelled: number; no_show: number;
    schedule: { id: string; patient_id: string; patient: string; doctor: string; start: string; end: string; status: string }[];
    workload: { doctor: string; count: number }[];
  };
  money?: { collected_today: number; debt: number };
  payments?: { id: string; patient_id: string; patient: string; amount: number; method: string; time: string }[];
  revenue?: { day: string; amount: number }[];
  tasks?: { id: string; patient_id: string; patient: string; title: string; due_date: string }[];
  low_stock?: { id: string; name: string; unit: string; quantity: number; min_quantity: number }[];
  lab?: { id: string; patient_id: string; patient: string; description: string; due_date: string; late: boolean; status: string }[];
  activity?: { id: string; action: string; user_name: string | null; time: string }[];
};

const STATUS_TONE: Record<string, "slate" | "green" | "red" | "amber" | "blue"> = {
  scheduled: "blue", confirmed: "blue", arrived: "amber", in_progress: "amber", completed: "green", cancelled: "slate", no_show: "red",
};

function Kpi({ icon: Icon, tone, label, value, hint, to }: { icon: LucideIcon; tone: string; label: string; value: string; hint?: string; to: string }) {
  return (
    <Link to={to} className="group block rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm transition hover:border-brand-500 hover:shadow-md">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-medium text-slate-500">{label}</p>
        <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}><Icon size={18} aria-hidden /></span>
      </div>
      <p className="mt-2 break-words text-xl font-bold text-navy-900 tabular-nums sm:text-2xl">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
    </Link>
  );
}

function Panel({ title, to, children, className = "" }: { title: string; to?: string; children: ReactNode; className?: string }) {
  const { t } = useT();
  return (
    <Card className={className}>
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="font-semibold text-navy-900">{title}</h2>
        {to && <Link to={to} className="text-sm font-medium text-brand-700 hover:underline">{t("dash.all")}</Link>}
      </div>
      {children}
    </Card>
  );
}

function Chart({ data }: { data: { day: string; amount: number }[] }) {
  const money = useMoney();
  const { t } = useT();
  const max = Math.max(1, ...data.map((d) => Number(d.amount)));
  const total = data.reduce((sum, d) => sum + Number(d.amount), 0);
  return (
    <>
      <p className="text-2xl font-bold text-navy-900 tabular-nums">{money(total)}</p>
      <p className="mb-3 text-xs text-slate-500">{t("dash.last14")}</p>
      <div className="flex h-36 items-end gap-1" role="img" aria-label={`${t("dash.revenue")}: ${money(total)}`}>
        {data.map((d) => (
          <div key={d.day} className="flex h-full flex-1 items-end" title={`${formatDate(d.day)}: ${money(Number(d.amount))}`}>
            <div className="w-full rounded-t bg-brand-500 hover:bg-brand-700" style={{ height: `${Math.max(Number(d.amount) > 0 ? 4 : 1, (Number(d.amount) / max) * 100)}%` }} />
          </div>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-slate-400"><span>{formatDate(data[0].day).slice(0, 5)}</span><span>{formatDate(data[data.length - 1].day).slice(0, 5)}</span></div>
    </>
  );
}

export function Dashboard() {
  const { t } = useT();
  const { me, can } = useMe();
  const money = useMoney();
  const [branch, setBranch] = useState("");
  const branches = useGet<Branch[]>("/branches", can("branches.view"));
  const data = useGet<Overview>(`/dashboard${branch ? `?branch_id=${branch}` : ""}`);
  return (
    <>
      <PageTitle title={`${t("dash.hello")}, ${me.user.full_name}`}>
        {(branches.data?.length ?? 0) > 1 && (
          <Select label={t("patient.branch")} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{t("common.allBranches")}</option>
            {branches.data!.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </Select>
        )}
      </PageTitle>
      <Ready queries={[data]}>{() => {
        const d = data.data!;
        const visit = d.appointments;
        const link = (id: string, name: string) => can("patients.view") ? <Link className="font-medium hover:underline" to={`/patients/${id}`}>{name}</Link> : <span className="font-medium">{name}</span>;
        const nothing = !visit && !d.money && !d.patients && !d.low_stock && !d.lab;
        return (
          <div className="space-y-4">
            <p className="-mt-3 text-sm text-slate-500">{formatDate(d.today)}{visit?.own_only ? ` · ${t("dash.mine")}` : ""}</p>
            {nothing && <Card><Empty text={t("dash.empty")} /></Card>}
            <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
              {visit && <Kpi to="/calendar" icon={CalendarDays} tone="bg-brand-50 text-brand-700" label={t("dash.visits")} value={String(visit.total)} hint={`${t("status.arrived")}: ${visit.waiting} · ${t("status.no_show")}: ${visit.no_show}`} />}
              {d.money && <Kpi to="/cash" icon={Wallet} tone="bg-green-100 text-green-700" label={t("dash.collected")} value={money(Number(d.money.collected_today))} />}
              {d.patients && <Kpi to="/patients" icon={UsersRound} tone="bg-teal-100 text-teal-700" label={t("dash.total")} value={String(d.patients.total)} hint={`${t("dash.month")}: ${d.patients.new_month}`} />}
              {d.money && <Kpi to="/patients" icon={AlertTriangle} tone="bg-amber-100 text-amber-700" label={t("dash.debt")} value={money(Number(d.money.debt))} />}
              {d.low_stock && !d.money && <Kpi to="/inventory" icon={Package} tone="bg-red-100 text-red-700" label={t("dash.lowStock")} value={String(d.low_stock.length)} />}
              {d.lab && !d.money && <Kpi to="/lab" icon={FlaskConical} tone="bg-violet-100 text-violet-700" label={t("nav.lab")} value={String(d.lab.length)} />}
            </div>
            <div className="grid gap-4 lg:grid-cols-5">
              {visit && (
                <Panel title={t("dash.schedule")} to="/calendar" className={d.revenue ? "lg:col-span-3" : "lg:col-span-5"}>
                  {visit.schedule.length === 0 ? <Empty text={t("cal.empty")} /> : (
                    <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
                      {visit.schedule.map((a) => (
                        <li key={a.id} className="flex items-center gap-3 py-2 text-sm">
                          <span className="w-12 shrink-0 font-semibold tabular-nums text-navy-900">{a.start}</span>
                          <span className="min-w-0 flex-1 truncate">{link(a.patient_id, a.patient)}<span className="block text-xs text-slate-500">{a.doctor}</span></span>
                          <Badge tone={STATUS_TONE[a.status]}>{t(`status.${a.status}` as Key)}</Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                </Panel>
              )}
              {d.revenue && <Panel title={t("dash.revenue")} to="/reports" className="lg:col-span-2"><Chart data={d.revenue} /></Panel>}
            </div>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {visit && visit.workload.length > 0 && (
                <Panel title={t("dash.workload")}>
                  <ul className="space-y-2">
                    {visit.workload.map((w) => (
                      <li key={w.doctor} className="text-sm">
                        <div className="flex justify-between gap-2"><span className="truncate">{w.doctor}</span><span className="font-semibold tabular-nums">{w.count}</span></div>
                        <div className="mt-1 h-1.5 rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand-500" style={{ width: `${(w.count / visit.workload[0].count) * 100}%` }} /></div>
                      </li>
                    ))}
                  </ul>
                </Panel>
              )}
              {d.payments && (
                <Panel title={t("dash.payments")} to="/cash">
                  {d.payments.length === 0 ? <Empty text={t("rem.none")} /> : (
                    <ul className="divide-y divide-slate-100 text-sm">
                      {d.payments.map((p) => (
                        <li key={p.id} className="flex justify-between gap-2 py-2">
                          <span className="min-w-0 truncate">{link(p.patient_id, p.patient)}<span className="block text-xs text-slate-500">{p.time} · {t(`pay.${p.method}` as Key)}</span></span>
                          <span className="whitespace-nowrap font-semibold tabular-nums">{money(Number(p.amount))}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </Panel>
              )}
              {d.tasks && (
                <Panel title={t("dash.tasks")} to="/reminders">
                  {d.tasks.length === 0 ? <Empty text={t("rem.none")} /> : (
                    <ul className="divide-y divide-slate-100 text-sm">{d.tasks.map((x) => <li key={x.id} className="py-2">{link(x.patient_id, x.patient)}<span className="block text-xs text-slate-500">{formatDate(x.due_date)} · {x.title}</span></li>)}</ul>
                  )}
                </Panel>
              )}
              {d.low_stock && (
                <Panel title={t("dash.lowStock")} to="/inventory">
                  {d.low_stock.length === 0 ? <Empty text={t("rem.none")} /> : (
                    <ul className="divide-y divide-slate-100 text-sm">{d.low_stock.map((s) => <li key={s.id} className="flex justify-between gap-2 py-2"><span>{s.name}</span><Badge tone="red">{Number(s.quantity)} / {Number(s.min_quantity)} {s.unit}</Badge></li>)}</ul>
                  )}
                </Panel>
              )}
              {d.lab && (
                <Panel title={t("dash.lab")} to="/lab">
                  {d.lab.length === 0 ? <Empty text={t("lab.empty")} /> : (
                    <ul className="divide-y divide-slate-100 text-sm">{d.lab.map((o) => <li key={o.id} className="flex justify-between gap-2 py-2"><span className="min-w-0 truncate">{link(o.patient_id, o.patient)}<span className="block text-xs text-slate-500">{o.description}</span></span><Badge tone={o.late ? "red" : "blue"}>{formatDate(o.due_date)}</Badge></li>)}</ul>
                  )}
                </Panel>
              )}
              {d.activity && (
                <Panel title={t("dash.activity")} to="/audit">
                  <ul className="divide-y divide-slate-100 text-sm">{d.activity.map((l) => <li key={l.id} className="py-2">{t(`audit.${l.action}` as Key) || l.action}<span className="block text-xs text-slate-500">{l.time} · {l.user_name ?? "—"}</span></li>)}</ul>
                </Panel>
              )}
            </div>
          </div>
        );
      }}</Ready>
    </>
  );
}
