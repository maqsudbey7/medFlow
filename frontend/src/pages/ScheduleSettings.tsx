import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Branch, Doctor, Interval, Room, StaffUser } from "../lib/types";
import { Button, Card, Empty, ErrorNote, Field, Loading, PageTitle, Select } from "../ui";

type DoctorBody = Pick<Doctor, "user_id" | "specialty" | "default_duration_min" | "buffer_min" | "is_active" | "commission_percent" | "salary" | "per_procedure">;

export function ScheduleSettings() {
  const { t } = useT();
  const { me } = useMe();
  const clinicWide = me.permissions["schedule.manage"] === null;
  const doctors = useQuery({ queryKey: ["doctors"], queryFn: () => api<Doctor[]>("/doctors") });
  const branches = useQuery({ queryKey: ["branches"], queryFn: () => api<Branch[]>("/branches") });
  const [selected, setSelected] = useState("");
  const [branchChoice, setBranch] = useState("");
  const allowed = me.permissions["schedule.manage"];
  const usable = branches.data?.filter((b) => b.is_active && (allowed === null || allowed?.includes(b.id))) ?? [];
  const branchId = branchChoice || usable[0]?.id || "";
  const doctor = doctors.data?.find((d) => d.id === selected);

  if (doctors.error || branches.error) return <ErrorNote error={doctors.error ?? branches.error} />;
  if (!doctors.data || !branches.data) return <Loading />;
  return (
    <>
      <PageTitle title={t("nav.schedule")} />
      <Card className="mb-5">
        <h2 className="mb-3 font-semibold">{t("set.doctors")}</h2>
        {doctors.data.length === 0 ? <Empty text={t("cal.noDoctors")} /> : (
          <div className="mb-4 flex flex-wrap gap-2">
            {doctors.data.map((d) => (
              <Button key={d.id} variant={d.id === selected ? "primary" : "secondary"} aria-pressed={d.id === selected} onClick={() => setSelected(d.id)}>
                {d.full_name}{d.is_active ? "" : ` (${t("common.inactive")})`}
              </Button>
            ))}
          </div>
        )}
        {clinicWide && <DoctorForm key={doctor?.id ?? "new"} doctor={doctor} doctors={doctors.data} onSaved={(d) => setSelected(d.id)} onNew={() => setSelected("")} />}
      </Card>
      {doctor && (
        <>
          <Card className="mb-5">
            <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
              <h2 className="font-semibold">{t("set.hours")}: {doctor.full_name}</h2>
              <Select label={t("patient.branch")} value={branchId} onChange={(e) => setBranch(e.target.value)}>
                {usable.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </Select>
            </div>
            {branchId && <Hours key={doctor.id + branchId} doctorId={doctor.id} branchId={branchId} />}
          </Card>
          {clinicWide && <TimeOff key={doctor.id} doctorId={doctor.id} />}
        </>
      )}
      <Rooms branches={usable} />
    </>
  );
}

function DoctorForm({ doctor, doctors, onSaved, onNew }: {
  doctor?: Doctor; doctors: Doctor[]; onSaved: (d: Doctor) => void; onNew: () => void;
}) {
  const { t } = useT();
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<StaffUser[]>("/users") });
  const [values, setValues] = useState<DoctorBody>({
    user_id: doctor?.user_id ?? "", specialty: doctor?.specialty ?? "", is_active: doctor?.is_active ?? true,
    default_duration_min: doctor?.default_duration_min ?? 30, buffer_min: doctor?.buffer_min ?? 0,
    commission_percent: doctor?.commission_percent ?? 0,
    salary: doctor?.salary ?? 0, per_procedure: doctor?.per_procedure ?? 0,
  });
  const update = (patch: Partial<DoctorBody>) => setValues({ ...values, ...patch });
  const save = useMutation({
    mutationFn: () => api<Doctor>(doctor ? `/doctors/${doctor.id}` : "/doctors", doctor ? "PUT" : "POST",
      { ...values, specialty: values.specialty?.trim() || null }),
    onSuccess: onSaved,
  });
  const free = users.data?.filter((u) => u.id === doctor?.user_id || (u.is_active && !doctors.some((d) => d.user_id === u.id))) ?? [];
  return (
    <form className="grid gap-3 sm:grid-cols-4" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate(); }}>
      <Select label={t("set.employee")} required disabled={!!doctor} value={values.user_id} onChange={(e) => update({ user_id: e.target.value })}>
        <option value="">—</option>
        {free.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
      </Select>
      <Field label={t("set.specialty")} maxLength={100} value={values.specialty ?? ""} onChange={(e) => update({ specialty: e.target.value })} />
      <Field label={t("set.defaultDuration")} type="number" required min={5} max={480} step={5} value={values.default_duration_min}
        onChange={(e) => update({ default_duration_min: Number(e.target.value) })} />
      <Field label={t("set.buffer")} type="number" required min={0} max={120} step={5} value={values.buffer_min}
        onChange={(e) => update({ buffer_min: Number(e.target.value) })} />
      <Field label={t("set.commission")} type="number" required min={0} max={100} step={0.5} value={values.commission_percent}
        onChange={(e) => update({ commission_percent: Number(e.target.value) })} />
      <Field label={t("set.perProcedure")} type="number" min={0} value={values.per_procedure} onChange={(e) => update({ per_procedure: Number(e.target.value) })} />
      <Field label={t("set.salary")} type="number" min={0} value={values.salary} onChange={(e) => update({ salary: Number(e.target.value) })} />
      <div className="flex flex-wrap items-center gap-3 sm:col-span-4">
        <Button type="submit" disabled={save.isPending}>{t(doctor ? "common.save" : "set.addDoctor")}</Button>
        {doctor && <>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={values.is_active} onChange={(e) => update({ is_active: e.target.checked })} />{t("common.active")}</label>
          <Button variant="secondary" onClick={onNew}>{t("set.addDoctor")}</Button>
        </>}
      </div>
      <div className="sm:col-span-4"><ErrorNote error={users.error ?? save.error} /></div>
    </form>
  );
}

function Hours({ doctorId, branchId }: { doctorId: string; branchId: string }) {
  const url = `/doctors/${doctorId}/schedule`;
  const query = useQuery({
    queryKey: ["schedule", doctorId, branchId],
    queryFn: () => api<Interval[]>(`${url}?branch_id=${branchId}`),
    refetchOnWindowFocus: false,
  });
  if (query.error) return <ErrorNote error={query.error} />;
  if (!query.data) return <Loading />;
  const initial = query.data.map((i) => ({ ...i, start_time: i.start_time.slice(0, 5), end_time: i.end_time.slice(0, 5) }));
  return <HoursForm url={url} branchId={branchId} initial={initial} />;
}

function HoursForm({ url, branchId, initial }: { url: string; branchId: string; initial: Interval[] }) {
  const { t } = useT();
  const [rows, setRows] = useState(initial);
  const [dirty, setDirty] = useState(false);
  const change = (next: Interval[]) => { setRows(next); setDirty(true); };
  const save = useMutation({
    mutationFn: () => api<Interval[]>(url, "PUT", { branch_id: branchId, intervals: rows }),
    onSuccess: () => setDirty(false),
  });
  const patch = (row: Interval, value: Partial<Interval>) => change(rows.map((r) => (r === row ? { ...r, ...value } : r)));
  const copyMonday = () => {
    const monday = rows.filter((r) => r.weekday === 0);
    change([...monday, ...[1, 2, 3, 4].flatMap((d) => monday.map((r) => ({ ...r, weekday: d }))), ...rows.filter((r) => r.weekday > 4)]);
  };
  const input = "rounded-lg border border-slate-300 px-2 py-1 text-sm";
  return (
    <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <p className="mb-3 text-sm text-slate-600">{t("set.hoursHint")}</p>
      <ul className="divide-y divide-slate-100">
        {[0, 1, 2, 3, 4, 5, 6].map((day) => {
          const name = t(`day.${day}` as Key);
          return (
            <li key={day} className="flex flex-wrap items-center gap-3 py-2">
              <span className="w-28 text-sm font-medium">{name}</span>
              {rows.filter((r) => r.weekday === day).map((row, index) => (
                <span key={index} className="flex items-center gap-1">
                  <input type="time" required step={300} className={input} aria-label={`${name} ${t("set.from")}`} value={row.start_time} onChange={(e) => patch(row, { start_time: e.target.value })} />
                  –
                  <input type="time" required step={300} className={input} aria-label={`${name} ${t("set.to")}`} value={row.end_time} onChange={(e) => patch(row, { end_time: e.target.value })} />
                  <button type="button" className="px-1 text-slate-500 hover:text-red-700" aria-label={`${name}: ${t("set.remove")}`} onClick={() => change(rows.filter((r) => r !== row))}>✕</button>
                </span>
              ))}
              <Button variant="secondary" onClick={() => {
                const first = !rows.some((r) => r.weekday === day);
                change([...rows, { weekday: day, start_time: first ? "09:00" : "14:00", end_time: first ? "13:00" : "18:00" }]);
              }}>+ {t("set.addInterval")}</Button>
            </li>
          );
        })}
      </ul>
      <ErrorNote error={save.error} />
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={!dirty || save.isPending}>{t("common.save")}</Button>
        <Button variant="secondary" onClick={copyMonday}>{t("set.copyMonday")}</Button>
        {save.isSuccess && !dirty && <span role="status" className="text-sm text-green-700">{t("common.saved")}</span>}
      </div>
    </form>
  );
}

type Away = { id: string; starts_at: string; ends_at: string; reason: string | null; affected_appointments: number };

const stamp = (value: string) => `${formatDate(value.slice(0, 10))} ${value.slice(11)}`;

function TimeOff({ doctorId }: { doctorId: string }) {
  const { t } = useT();
  const url = `/doctors/${doctorId}/time-off`;
  const list = useQuery({ queryKey: ["time-off", doctorId], queryFn: () => api<Away[]>(url) });
  const [values, setValues] = useState({ starts_at: "", ends_at: "", reason: "" });
  const add = useMutation({
    mutationFn: () => api<Away>(url, "POST", { ...values, reason: values.reason.trim() || null }),
    onSuccess: () => setValues({ starts_at: "", ends_at: "", reason: "" }),
  });
  const cancel = useMutation({ mutationFn: (id: string) => api(`/time-off/${id}/cancel`, "POST") });
  return (
    <Card className="mb-5">
      <h2 className="mb-3 font-semibold">{t("set.timeOff")}</h2>
      <ErrorNote error={list.error ?? add.error ?? cancel.error} />
      <ul className="mb-3 divide-y divide-slate-100 text-sm">
        {list.data?.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
            <span className="tabular-nums">{stamp(item.starts_at)} – {stamp(item.ends_at)}</span>
            <span className="text-slate-500">{item.reason}</span>
            <Button variant="secondary" disabled={cancel.isPending} onClick={() => cancel.mutate(item.id)}>{t("common.cancel")}</Button>
          </li>
        ))}
      </ul>
      {!!add.data?.affected_appointments && (
        <p role="alert" className="mb-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm">{t("set.affected")} {add.data.affected_appointments}</p>
      )}
      <form className="grid gap-3 sm:grid-cols-4" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <Field label={t("set.from")} type="datetime-local" required step={300} value={values.starts_at} onChange={(e) => setValues({ ...values, starts_at: e.target.value })} />
        <Field label={t("set.to")} type="datetime-local" required step={300} value={values.ends_at} onChange={(e) => setValues({ ...values, ends_at: e.target.value })} />
        <Field label={t("set.reason")} maxLength={200} value={values.reason} onChange={(e) => setValues({ ...values, reason: e.target.value })} />
        <div className="self-end"><Button type="submit" disabled={add.isPending}>{t("common.add")}</Button></div>
      </form>
    </Card>
  );
}

function Rooms({ branches }: { branches: Branch[] }) {
  const { t } = useT();
  const rooms = useQuery({ queryKey: ["rooms"], queryFn: () => api<Room[]>("/rooms") });
  const [name, setName] = useState("");
  const [branchChoice, setBranch] = useState("");
  const branchId = branchChoice || branches[0]?.id || "";
  const add = useMutation({ mutationFn: () => api("/rooms", "POST", { branch_id: branchId, name }), onSuccess: () => setName("") });
  const toggle = useMutation({
    mutationFn: (r: Room) => api(`/rooms/${r.id}`, "PUT", { branch_id: r.branch_id, name: r.name, is_active: !r.is_active }),
  });
  return (
    <Card>
      <h2 className="mb-3 font-semibold">{t("set.rooms")}</h2>
      <ErrorNote error={rooms.error ?? add.error ?? toggle.error} />
      <ul className="mb-3 divide-y divide-slate-100 text-sm">
        {rooms.data?.filter((r) => branches.some((b) => b.id === r.branch_id)).map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
            <span className="font-medium">{r.name}</span>
            <span className="text-slate-500">{branches.find((b) => b.id === r.branch_id)?.name}</span>
            <label className="flex items-center gap-2"><input type="checkbox" checked={r.is_active} disabled={toggle.isPending} onChange={() => toggle.mutate(r)} />{t("common.active")}</label>
          </li>
        ))}
      </ul>
      <form className="grid gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); if (name.trim()) add.mutate(); }}>
        <Field label={t("set.roomName")} required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        <Select label={t("patient.branch")} value={branchId} onChange={(e) => setBranch(e.target.value)}>
          {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
        </Select>
        <div className="self-end"><Button type="submit" disabled={add.isPending}>{t("common.add")}</Button></div>
      </form>
    </Card>
  );
}
