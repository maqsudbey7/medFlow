import { useMutation, useQuery } from "@tanstack/react-query";
import { useDeferredValue, useEffect, useRef, useState, type FormEvent, type MouseEvent, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../lib/api";
import { useMe } from "../lib/auth";
import { addDays, todayIn, toMinutes, toTime, weekday, weekStart } from "../lib/calendar";
import { formatDate, formatPhone } from "../lib/format";
import { useSelectedBranch } from "../lib/branch";
import { useT, type Key } from "../lib/i18n";
import { Waitlist } from "./Extras";
import type { Appointment, Branch, Doctor, Page, Patient, Room } from "../lib/types";
import { Button, Card, Empty, ErrorNote, Field, Loading, PageTitle, Select } from "../ui";

const STATUS_STYLE: Record<string, string> = {
  scheduled: "border-blue-400 bg-blue-50", confirmed: "border-indigo-500 bg-indigo-50",
  arrived: "border-amber-500 bg-amber-50", in_progress: "border-orange-500 bg-orange-100",
  completed: "border-green-600 bg-green-50", cancelled: "border-slate-300 bg-slate-100 text-slate-500 line-through",
  no_show: "border-red-500 bg-red-50",
};
const PX_PER_MINUTE = 1.1;

type Slot = { date: string; time: string; doctorId: string };
type Open = { kind: "new"; slot: Slot } | { kind: "view"; appointment: Appointment } | null;

export function Calendar() {
  const { t } = useT();
  const { me, can } = useMe();
  const [params] = useSearchParams();
  const today = todayIn(me.clinic.timezone);
  const [date, setDate] = useState(params.get("date") ?? today);
  const [view, setView] = useState<"day" | "week" | "month">("day");
  const { branch: branchChoice, setBranch } = useSelectedBranch();
  const [doctorChoice, setDoctor] = useState("");
  const [open, setOpen] = useState<Open>(null);

  const branches = useQuery({ queryKey: ["branches"], queryFn: () => api<Branch[]>("/branches") });
  const doctors = useQuery({ queryKey: ["doctors"], queryFn: () => api<Doctor[]>("/doctors") });
  const usable = branches.data?.filter((b) => b.is_active && can("appointments.view", b.id)) ?? [];
  const branchId = usable.find((b) => b.id === branchChoice)?.id ?? usable[0]?.id ?? "";
  const from = view === "day" ? date : view === "week" ? weekStart(date) : weekStart(`${date.slice(0, 7)}-01`);
  const to = view === "day" ? date : addDays(from, view === "week" ? 6 : 41);
  const step = view === "day" ? 1 : view === "week" ? 7 : 30;
  const list = useQuery({
    queryKey: ["appointments", branchId, from, to],
    queryFn: () => api<Appointment[]>(`/appointments?date_from=${from}&date_to=${to}&branch_id=${branchId}`),
    enabled: !!branchId,
    refetchInterval: 30_000, // other receptionists book at the same time
  });

  const appointments = list.data ?? [];
  const inBranch = (doctors.data ?? []).filter((d) =>
    (d.is_active && d.branch_ids.includes(branchId)) || appointments.some((a) => a.doctor_id === d.id));
  const doctorId = inBranch.some((d) => d.id === doctorChoice) ? doctorChoice : inBranch[0]?.id ?? "";
  const canBook = can("appointments.manage", branchId) && inBranch.length > 0;

  const columns = view === "day"
    ? inBranch.map((d) => ({
      key: d.id, title: d.full_name, date, doctorId: d.id,
      items: appointments.filter((a) => a.doctor_id === d.id),
    }))
    : Array.from({ length: 7 }, (_, i) => addDays(from, i)).map((day) => ({
      key: day, title: `${t(`day.${weekday(day)}` as Key)}, ${formatDate(day).slice(0, 5)}`, date: day, doctorId,
      items: appointments.filter((a) => a.date === day && a.doctor_id === doctorId),
    }));

  const newSlot = (slot: Partial<Slot> = {}) =>
    setOpen({ kind: "new", slot: { date: date < today ? today : date, time: "09:00", doctorId, ...slot } });

  const error = branches.error ?? doctors.error ?? list.error;
  return (
    <>
      <PageTitle title={t("nav.calendar")}>
        {canBook && <Button onClick={() => newSlot()}>{t("cal.new")}</Button>}
      </PageTitle>
      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <Button variant="secondary" aria-label={t("common.prev")} onClick={() => setDate(view === "month" ? addDays(`${date.slice(0, 7)}-01`, -1) : addDays(date, -step))}>←</Button>
          <Button variant="secondary" onClick={() => setDate(today)}>{t("cal.today")}</Button>
          <Button variant="secondary" aria-label={t("common.next")} onClick={() => setDate(view === "month" ? addDays(`${date.slice(0, 7)}-01`, 31) : addDays(date, step))}>→</Button>
          <Field label={t("cal.date")} type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
          <Select label={t("patient.branch")} value={branchId} onChange={(e) => setBranch(e.target.value)}>
            {usable.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </Select>
          {view === "week" && (
            <Select label={t("cal.doctor")} value={doctorId} onChange={(e) => setDoctor(e.target.value)}>
              {inBranch.map((d) => <option key={d.id} value={d.id}>{d.full_name}</option>)}
            </Select>
          )}
          <div className="flex gap-1 sm:ml-auto">
            {(["day", "week", "month"] as const).map((v) => (
              <Button key={v} variant={view === v ? "primary" : "secondary"} aria-pressed={view === v} onClick={() => setView(v)}>{t(`cal.${v}`)}</Button>
            ))}
          </div>
        </div>
      </Card>
      <ErrorNote error={error} onRetry={() => list.refetch()} />
      {!doctors.data || !branches.data || (branchId && !list.data) ? (!error && <Loading />)
        : inBranch.length === 0 ? <Card><Empty text={t("cal.noDoctors")} /></Card>
          : view === "month" ? <Month from={from} month={date.slice(0, 7)} today={today} items={appointments} onPick={(day) => { setDate(day); setView("day"); }} />
          : <Grid columns={columns} onOpen={(a) => setOpen({ kind: "view", appointment: a })}
              onSlot={canBook ? (slot) => slot.date >= today && newSlot(slot) : undefined} />}
      {branchId && <div className="mt-4"><Waitlist branchId={branchId} /></div>}
      {open?.kind === "new" && (
        <Modal title={t("cal.new")} onClose={() => setOpen(null)}>
          <Booking branchId={branchId} doctors={inBranch} slot={open.slot} patientId={params.get("patient")}
            onDone={(a) => { setDate(a.date); setOpen(null); }} />
        </Modal>
      )}
      {open?.kind === "view" && (
        <Modal title={t("cal.details")} onClose={() => setOpen(null)}>
          <Details key={open.appointment.id + open.appointment.version} appointment={open.appointment} doctors={inBranch}
            onChange={(a) => { setDate(a.date); setOpen({ kind: "view", appointment: a }); }} />
        </Modal>
      )}
    </>
  );
}

function Month({ from, month, today, items, onPick }: { from: string; month: string; today: string; items: Appointment[]; onPick: (day: string) => void }) {
  const { t } = useT();
  return (
    <div className="grid grid-cols-7 gap-px overflow-hidden rounded-xl border border-slate-200 bg-slate-200 text-sm">
      {[0, 1, 2, 3, 4, 5, 6].map((d) => <p key={d} className="bg-slate-50 py-1.5 text-center text-xs font-semibold text-slate-500">{t(`day.${d}` as Key).slice(0, 2)}</p>)}
      {Array.from({ length: 42 }, (_, i) => addDays(from, i)).map((day) => {
        const count = items.filter((a) => a.date === day && a.status !== "cancelled").length;
        return (
          <button key={day} onClick={() => onPick(day)} aria-label={`${formatDate(day)}: ${count}`}
            className={`flex min-h-16 flex-col items-center gap-1 py-1.5 hover:bg-brand-50 ${day.startsWith(month) ? "bg-white" : "bg-slate-50 text-slate-400"}`}>
            <span className={`flex h-7 w-7 items-center justify-center rounded-full tabular-nums ${day === today ? "bg-brand-600 font-bold text-white" : ""}`}>{Number(day.slice(8))}</span>
            {count > 0 && <span className="rounded-full bg-brand-50 px-2 text-xs font-semibold text-brand-700">{count}</span>}
          </button>
        );
      })}
    </div>
  );
}

type Column = { key: string; title: string; date: string; doctorId: string; items: Appointment[] };

function Grid({ columns, onOpen, onSlot }: {
  columns: Column[]; onOpen: (a: Appointment) => void; onSlot?: (slot: Slot) => void;
}) {
  const all = columns.flatMap((c) => c.items);
  const first = Math.floor(Math.min(480, ...all.map((a) => toMinutes(a.start))) / 60) * 60;
  const last = Math.ceil(Math.max(1200, ...all.map((a) => toMinutes(a.end))) / 60) * 60;
  const height = (last - first) * PX_PER_MINUTE;
  const hours = Array.from({ length: (last - first) / 60 }, (_, i) => first + i * 60);

  const click = (column: Column) => (event: MouseEvent<HTMLDivElement>) => {
    if (event.target !== event.currentTarget || !onSlot) return;
    const offset = event.clientY - event.currentTarget.getBoundingClientRect().top;
    const minutes = first + Math.floor(offset / PX_PER_MINUTE / 15) * 15;
    onSlot({ date: column.date, time: toTime(minutes), doctorId: column.doctorId });
  };

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <div className="flex min-w-max">
        <div className="w-14 shrink-0 text-right text-xs text-slate-500">
          <div className="h-10 border-b border-slate-200" />
          <div className="relative" style={{ height }}>
            {hours.map((h) => <span key={h} className="absolute right-2" style={{ top: (h - first) * PX_PER_MINUTE }}>{toTime(h)}</span>)}
          </div>
        </div>
        {columns.map((column) => (
          <div key={column.key} className="w-44 flex-1 border-l border-slate-200">
            <h2 className="flex h-10 items-center justify-center truncate border-b border-slate-200 px-2 text-sm font-medium">{column.title}</h2>
            <div className={`relative ${onSlot ? "cursor-pointer" : ""}`} style={{
              height,
              backgroundImage: "linear-gradient(to bottom, #e2e8f0 1px, transparent 1px)",
              backgroundSize: `100% ${60 * PX_PER_MINUTE}px`,
            }} onClick={click(column)}>
              {column.items.map((a) => (
                <button key={a.id} onClick={() => onOpen(a)}
                  className={`absolute overflow-hidden rounded border-l-4 px-1.5 text-left text-xs leading-tight hover:brightness-95 ${STATUS_STYLE[a.status]} ${a.status === "cancelled" ? "right-1 w-1/3" : "left-1 right-1"}`}
                  style={{ top: (toMinutes(a.start) - first) * PX_PER_MINUTE, height: Math.max(18, (toMinutes(a.end) - toMinutes(a.start)) * PX_PER_MINUTE - 1) }}>
                  <span className="font-semibold tabular-nums">{a.start}</span> {a.patient_name}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const { t } = useT();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title}
      className="m-auto max-h-[90vh] w-[min(36rem,95vw)] overflow-y-auto rounded-xl p-5 shadow-xl backdrop:bg-navy-900/50">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold">{title}</h2>
        <Button variant="secondary" onClick={onClose}>{t("cal.close")}</Button>
      </div>
      {children}
    </dialog>
  );
}

type SlotValues = { date: string; time: string; doctorId: string; roomId: string; duration: number; override: boolean };

const slotBody = (v: SlotValues) => ({
  doctor_id: v.doctorId, room_id: v.roomId || null, starts_at: `${v.date}T${v.time}`,
  duration_min: v.duration, override_hours: v.override,
});

function SlotFields({ branchId, doctors, values, set, error }: {
  branchId: string; doctors: Doctor[]; values: SlotValues; set: (v: SlotValues) => void; error: ApiError | null;
}) {
  const { t } = useT();
  const rooms = useQuery({ queryKey: ["rooms"], queryFn: () => api<Room[]>("/rooms") });
  const update = (patch: Partial<SlotValues>) => set({ ...values, ...patch });
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Select label={t("cal.doctor")} value={values.doctorId} onChange={(e) =>
        update({ doctorId: e.target.value, duration: doctors.find((d) => d.id === e.target.value)?.default_duration_min ?? values.duration })}>
        {doctors.map((d) => <option key={d.id} value={d.id}>{d.full_name}</option>)}
      </Select>
      <Select label={t("cal.room")} value={values.roomId} onChange={(e) => update({ roomId: e.target.value })}>
        <option value="">—</option>
        {rooms.data?.filter((r) => r.branch_id === branchId && r.is_active).map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
      </Select>
      <Field label={t("cal.date")} type="date" required value={values.date} onChange={(e) => update({ date: e.target.value })} />
      <Field label={t("cal.time")} type="time" required step={300} value={values.time} onChange={(e) => update({ time: e.target.value })} />
      <Field label={t("cal.duration")} type="number" required min={5} max={480} step={5} value={values.duration || ""}
        onChange={(e) => update({ duration: Number(e.target.value) })} />
      {(values.override || error?.details.can_override === true) && (
        <label className="flex items-center gap-2 self-end pb-2 text-sm">
          <input type="checkbox" checked={values.override} onChange={(e) => update({ override: e.target.checked })} />
          {t("cal.override")}
        </label>
      )}
    </div>
  );
}

function PatientPicker({ patient, onPick }: { patient: Patient | null; onPick: (p: Patient | null) => void }) {
  const { t } = useT();
  const [text, setText] = useState("");
  const q = useDeferredValue(text.trim());
  const found = useQuery({
    queryKey: ["patients", "picker", q],
    queryFn: () => api<Page<Patient>>(`/patients?${new URLSearchParams({ q, page_size: "6" })}`),
    enabled: !patient && q.length >= 2,
  });
  if (patient) return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 text-sm">
      <span className="font-medium">№{patient.card_number} {patient.last_name} {patient.first_name} · {formatPhone(patient.phone)}</span>
      <Button variant="secondary" onClick={() => onPick(null)}>{t("cal.change")}</Button>
    </div>
  );
  return (
    <div>
      <Field label={t("cal.findPatient")} value={text} autoFocus maxLength={100} onChange={(e) => setText(e.target.value)} />
      <ErrorNote error={found.error} />
      {q.length >= 2 && found.data && (
        <ul className="mt-1 divide-y divide-slate-100 rounded-lg border border-slate-200">
          {found.data.items.map((p) => (
            <li key={p.id}>
              <button type="button" className="w-full px-3 py-2 text-left text-sm hover:bg-brand-50" onClick={() => onPick(p)}>
                {p.last_name} {p.first_name} · {formatPhone(p.phone)}
              </button>
            </li>
          ))}
          {found.data.items.length === 0 && <li className="px-3 py-2 text-sm text-slate-500">
            {t("patients.empty")} · <Link className="text-brand-700 underline" to="/patients/new">{t("patients.new")}</Link></li>}
        </ul>
      )}
    </div>
  );
}

function Booking({ branchId, doctors, slot, patientId, onDone }: {
  branchId: string; doctors: Doctor[]; slot: Slot; patientId: string | null; onDone: (a: Appointment) => void;
}) {
  const { t } = useT();
  const preset = useQuery({ queryKey: ["patient", patientId], queryFn: () => api<Patient>(`/patients/${patientId}`), enabled: !!patientId });
  const [picked, setPicked] = useState<Patient | null | undefined>(undefined);
  const patient = picked === undefined ? preset.data ?? null : picked;
  const [note, setNote] = useState("");
  const [repeat, setRepeat] = useState(0);
  const [count, setCount] = useState(4);
  const [values, setValues] = useState<SlotValues>({
    ...slot, roomId: "", override: false,
    duration: doctors.find((d) => d.id === slot.doctorId)?.default_duration_min ?? 30,
  });
  const save = useMutation({
    mutationFn: async () => {
      const body = { ...slotBody(values), branch_id: branchId, patient_id: patient!.id, note: note.trim() || null };
      return repeat
        ? (await api<Appointment[]>("/appointments/series", "POST", { ...body, every_weeks: repeat, count }))[0]
        : api<Appointment>("/appointments", "POST", body);
    },
    onSuccess: onDone,
  });
  const submit = (e: FormEvent) => { e.preventDefault(); if (patient) save.mutate(); };
  return (
    <form className="space-y-3" onSubmit={submit}>
      <PatientPicker patient={patient} onPick={setPicked} />
      <SlotFields branchId={branchId} doctors={doctors} values={values} set={setValues} error={save.error as ApiError | null} />
      <Field label={t("cal.note")} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Select label={t("cal.repeat")} value={repeat} onChange={(e) => setRepeat(Number(e.target.value))}>
          <option value={0}>{t("cal.once")}</option><option value={1}>{t("cal.weekly")}</option><option value={2}>{t("cal.biweekly")}</option><option value={4}>{t("cal.monthly")}</option>
        </Select>
        {repeat > 0 && <Field label={t("cal.times")} type="number" min={2} max={24} value={count} onChange={(e) => setCount(Number(e.target.value))} />}
      </div>
      <ErrorNote error={save.error} />
      {!!(save.error as ApiError | null)?.details.date && <p className="text-sm text-red-700">{formatDate(String((save.error as ApiError).details.date))}</p>}
      <Button type="submit" disabled={!patient || save.isPending}>{t("common.save")}</Button>
    </form>
  );
}

type History = { status: string; starts_at: string; reason: string | null; user_name: string; created_at: string };

const stamp = (value: string) => `${formatDate(value.slice(0, 10))} ${value.slice(11)}`;

function Details({ appointment: a, doctors, onChange }: {
  appointment: Appointment; doctors: Doctor[]; onChange: (a: Appointment) => void;
}) {
  const { t } = useT();
  const { can } = useMe();
  const manage = can("appointments.manage", a.branch_id);
  const [reason, setReason] = useState<string | null>(null);
  const [moving, setMoving] = useState(false);
  const [values, setValues] = useState<SlotValues>({
    date: a.date, time: a.start, doctorId: a.doctor_id, roomId: a.room_id ?? "", override: false,
    duration: toMinutes(a.end) - toMinutes(a.start),
  });
  const history = useQuery({ queryKey: ["history", a.id], queryFn: () => api<History[]>(`/appointments/${a.id}/history`) });
  const status = useMutation({
    mutationFn: (next: string) => api<Appointment>(`/appointments/${a.id}/status`, "POST",
      { status: next, version: a.version, reason: next === "cancelled" ? reason?.trim() : null }),
    onSuccess: onChange,
  });
  const move = useMutation({
    mutationFn: () => api<Appointment>(`/appointments/${a.id}/reschedule`, "POST", { ...slotBody(values), version: a.version }),
    onSuccess: onChange,
  });
  return (
    <div className="space-y-4 text-sm">
      <div className={`rounded-lg border-l-4 p-3 ${STATUS_STYLE[a.status].replace("line-through", "")}`}>
        <p className="font-semibold"><Link className="underline" to={`/patients/${a.patient_id}`}>№{a.patient_card} {a.patient_name}</Link> · {formatPhone(a.patient_phone)}</p>
        <p>{formatDate(a.date)} {a.start}–{a.end} · {a.doctor_name}</p>
        <p>{t(`status.${a.status}` as Key)}</p>
        {a.note && <p>{a.note}</p>}
        {a.cancel_reason && <p>{t("cal.cancelReason")}: {a.cancel_reason}</p>}
      </div>
      {manage && (
        <div className="flex flex-wrap gap-2">
          {a.next_statuses.map((next) => (
            <Button key={next} variant={next === "cancelled" || next === "no_show" ? "danger" : "secondary"} disabled={status.isPending}
              onClick={() => (next === "cancelled" ? setReason("") : status.mutate(next))}>
              {t(`action.${next}` as Key)}
            </Button>
          ))}
          {a.can_reschedule && <Button variant="secondary" aria-expanded={moving} onClick={() => setMoving(!moving)}>{t("cal.reschedule")}</Button>}
        </div>
      )}
      {reason !== null && (
        <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); status.mutate("cancelled"); }}>
          <div className="flex-1"><Field label={t("cal.cancelReason")} autoFocus required minLength={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
          <Button type="submit" variant="danger" disabled={status.isPending}>{t("action.cancelled")}</Button>
        </form>
      )}
      {moving && (
        <form className="space-y-3 rounded-lg border border-slate-200 p-3" onSubmit={(e) => { e.preventDefault(); move.mutate(); }}>
          <SlotFields branchId={a.branch_id} doctors={doctors} values={values} set={setValues} error={move.error as ApiError | null} />
          <Button type="submit" disabled={move.isPending}>{t("common.save")}</Button>
        </form>
      )}
      <ErrorNote error={status.error ?? move.error ?? history.error} />
      <div>
        <h3 className="mb-1 font-semibold">{t("cal.history")}</h3>
        <ul className="space-y-1 text-xs text-slate-600">
          {history.data?.map((h) => (
            <li key={h.created_at + h.status}>{stamp(h.created_at)} · {h.user_name} · {t(`status.${h.status}` as Key)} ({stamp(h.starts_at)}){h.reason ? ` · ${h.reason}` : ""}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
