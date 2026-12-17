/** Reminder call list, reports and audit log. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { QuickForm, Ready, Section, Table, useGet, useMoney, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { addDays, todayIn } from "../lib/calendar";
import { formatDate, formatPhone } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Branch, StaffUser } from "../lib/types";
import { Button, ErrorNote, Field, PageTitle, Select } from "../ui";

type Reminders = {
  tomorrow: { id: string; patient_id: string; patient_name: string; phone: string; start: string; doctor_name: string; status: string }[];
  tasks: { id: string; patient_id: string; patient_name: string; phone: string; title: string; due_date: string; category: string; outcome: string | null }[];
};

const call = (phone: string) => <a className="whitespace-nowrap font-medium text-brand-700 underline" href={`tel:${phone}`}>{formatPhone(phone)}</a>;

export function Reminders() {
  const { t } = useT();
  const { can } = useMe();
  const data = useGet<Reminders>("/reminders");
  const send = useSend();
  const [open, setOpen] = useState("");
  const who = (r: { patient_id: string; patient_name: string }) => <Link className="hover:underline" to={`/patients/${r.patient_id}`}>{r.patient_name}</Link>;
  return (
    <>
      <PageTitle title={t("nav.reminders")} />
      <ErrorNote error={send.error} />
      <Ready queries={[data]}>{() => (
        <>
          <Section title={t("rem.tomorrow")}>
            <Table empty={t("rem.none")} head={[t("cal.time"), t("cal.patient"), t("patient.phone"), t("cal.doctor"), ""]}
              rows={data.data!.tomorrow.map((v) => [v.start, who(v), call(v.phone), v.doctor_name, t(`status.${v.status}` as Key)])} />
          </Section>
          <Section title={t("rem.tasks")}>
            <ul className="divide-y divide-slate-100 text-sm">
              {data.data!.tasks.length === 0 && <li className="py-3 text-slate-500">{t("rem.none")}</li>}
              {data.data!.tasks.map((x) => (
                <li key={x.id} className="space-y-2 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span>{who(x)} · {call(x.phone)}<span className="block text-xs text-slate-500">{formatDate(x.due_date)} · {t(`task.${x.category}` as Key)} · {x.title}{x.outcome ? ` · ${x.outcome}` : ""}</span></span>
                    {can("appointments.manage") && <Button variant="secondary" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? "" : x.id)}>{t("task.record")}</Button>}
                  </div>
                  {open === x.id && <QuickForm submit={t("common.save")} busy={send.isPending}
                    fields={[{ name: "outcome", label: "task.outcome" }, { name: "next_date", label: "task.next", type: "date", optional: true }]}
                    onSubmit={async (body) => { await send.mutateAsync({ path: `/tasks/${x.id}/follow-up`, body }); setOpen(""); }} />}
                </li>
              ))}
            </ul>
          </Section>
        </>
      )}</Ready>
    </>
  );
}

type Report = {
  invoiced: number; collected: number; refunded: number; expenses: number; cash_result: number; receivables: number;
  new_patients: number; no_show_rate: number | null; lab_costs: number;
  appointments: { status: string; count: number }[];
  services: { name: string; count: number; amount: number }[];
  doctors: { name: string; count: number; amount: number; percent: number; compensation: number; salary: number }[];
};

/** Excel-friendly CSV; cells that could run as formulas are neutralised. */
function downloadCsv(name: string, rows: (string | number)[][]) {
  const cell = (v: string | number) => {
    const text = typeof v === "string" && /^[=+\-@\t\r]/.test(v) ? `'${v}` : String(v);
    return `"${text.replace(/"/g, '""')}"`;
  };
  const url = URL.createObjectURL(new Blob(["﻿" + rows.map((r) => r.map(cell).join(";")).join("\n")], { type: "text/csv" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

export function Reports() {
  const { t } = useT();
  const { me, can } = useMe();
  const money = useMoney();
  const today = todayIn(me.clinic.timezone);
  const [from, setFrom] = useState(addDays(today, -29));
  const [to, setTo] = useState(today);
  const [branch, setBranch] = useState("");
  const branches = useGet<Branch[]>("/branches");
  const report = useGet<Report>(`/reports?date_from=${from}&date_to=${to}${branch ? `&branch_id=${branch}` : ""}`);
  return (
    <>
      <PageTitle title={t("nav.reports")} />
      <Section title={t("nav.reports")}>
        <div className="flex flex-wrap items-end gap-3">
          <Field label={t("rep.from")} type="date" value={from} onChange={(e) => e.target.value && setFrom(e.target.value)} />
          <Field label={t("rep.to")} type="date" value={to} onChange={(e) => e.target.value && setTo(e.target.value)} />
          <Select label={t("patient.branch")} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{t("common.allBranches")}</option>
            {branches.data?.filter((b) => can("reports.view", b.id)).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </Select>
        </div>
      </Section>
      <Ready queries={[report]}>{() => {
        const r = report.data!;
        const tiles: [Key, string][] = [
          ["rep.collected", money(r.collected)], ["rep.invoiced", money(r.invoiced)], ["rep.expenses", money(r.expenses)],
          ["rep.result", money(r.cash_result)], ["rep.receivables", money(r.receivables)], ["pay.refunded", money(r.refunded)],
          ["rep.labCosts", money(r.lab_costs)], ["rep.newPatients", String(r.new_patients)], ["rep.noShow", r.no_show_rate == null ? "—" : `${r.no_show_rate}%`],
        ];
        return (
          <>
            <div className="mb-3 grid gap-3 sm:grid-cols-3">
              {tiles.map(([key, value]) => (
                <div key={key} className="rounded-xl border border-slate-200 bg-white p-4">
                  <p className="text-sm text-slate-500">{t(key)}</p><p className="text-xl font-semibold text-navy-900 tabular-nums">{value}</p>
                </div>
              ))}
            </div>
            <p className="mb-4 text-xs text-slate-500">{t("rep.note")}</p>
            <Button variant="secondary" className="mb-4" onClick={() => downloadCsv(`medflow-${from}-${to}.csv`, [
              ...tiles.map(([key, value]) => [t(key), value]), [],
              [t("plan.service"), t("plan.quantity"), t("pay.amount")], ...r.services.map((s) => [s.name, s.count, s.amount]), [],
              [t("cal.doctor"), t("plan.quantity"), t("pay.amount"), "%", t("rep.share")], ...r.doctors.map((d) => [d.name, d.count, d.amount, d.percent, d.compensation]),
            ])}>{t("rep.download")}</Button>
            <Section title={t("rep.services")}>
              <Table empty={t("rem.none")} head={[t("plan.service"), t("plan.quantity"), t("pay.amount")]} rows={r.services.map((s) => [s.name, s.count, money(s.amount)])} />
            </Section>
            <Section title={t("rep.doctors")}>
              <Table empty={t("rem.none")} head={[t("cal.doctor"), t("plan.quantity"), t("pay.amount"), "%", t("rep.share"), t("rep.salary")]}
                rows={r.doctors.map((d) => [d.name, d.count, money(d.amount), d.percent, money(d.compensation), money(Number(d.salary))])} />
            </Section>
            <Section title={t("rep.appointments")}>
              <Table empty={t("rem.none")} head={[t("teeth.condition"), t("plan.quantity")]} rows={r.appointments.map((a) => [t(`status.${a.status}` as Key), a.count])} />
            </Section>
          </>
        );
      }}</Ready>
    </>
  );
}

type Log = { id: string; user_id: string | null; action: string; entity_type: string; created_at: string };

export function Audit() {
  const { t } = useT();
  const { me, can } = useMe();
  const [page, setPage] = useState(1);
  const logs = useGet<Log[]>(`/audit-logs?page=${page}`);
  const users = useGet<StaffUser[]>("/users", can("users.view"));
  const time = new Intl.DateTimeFormat("ru-RU", { timeZone: me.clinic.timezone, dateStyle: "short", timeStyle: "medium" });
  return (
    <>
      <PageTitle title={t("nav.audit")} />
      <Ready queries={[logs]}>{() => (
        <Section title={t("nav.audit")}>
          <Table empty={t("rem.none")} head={[t("audit.time"), t("audit.user"), t("audit.action")]}
            rows={logs.data!.map((l) => [time.format(new Date(l.created_at)), users.data?.find((u) => u.id === l.user_id)?.full_name ?? "—", t(`audit.${l.action}` as Key) || l.action])} />
          <div className="mt-3 flex gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("common.prev")}</Button>
            <Button variant="secondary" disabled={logs.data!.length < 50} onClick={() => setPage(page + 1)}>{t("common.next")}</Button>
          </div>
        </Section>
      )}</Ready>
    </>
  );
}
