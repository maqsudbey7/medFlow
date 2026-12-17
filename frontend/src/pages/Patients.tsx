import { zodResolver } from "@hookform/resolvers/zod";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { useDeferredValue, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { QuickForm, Section, useAsk, useMoney, useSend } from "../kit";
import { Odontogram } from "./Odontogram";
import { Money, Plans } from "./PatientTabs";
import { Activity, Consents, MedicalRecord, Warnings } from "./Record";
import { z } from "zod";
import { api, ApiError } from "../lib/api";
import { useMe } from "../lib/auth";
import { formatDate, formatPhone, normalizePhone } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Allergy, Appointment, Branch, Page, Patient } from "../lib/types";
import { Button, Card, Empty, ErrorNote, Field, Loading, PageTitle, Select } from "../ui";

const fullName = (p: Patient) => [p.last_name, p.first_name, p.middle_name].filter(Boolean).join(" ");

export function Patients() {
  const { t } = useT();
  const { can } = useMe();
  const [search, setSearch] = useState("");
  const [archived, setArchived] = useState(false);
  const [page, setPage] = useState(1);
  const [branch, setBranch] = useState("");
  const [since, setSince] = useState("");
  const [sort, setSort] = useState("name");
  const money = useMoney();
  const branches = useQuery({ queryKey: ["branches"], queryFn: () => api<Branch[]>("/branches"), enabled: can("branches.view") });
  const q = useDeferredValue(search);
  const list = useQuery({
    queryKey: ["patients", q, archived, page, branch, since, sort],
    queryFn: () => api<Page<Patient>>(`/patients?${new URLSearchParams({ q, archived: String(archived), page: String(page), sort, ...(branch && { branch_id: branch }), ...(since && { registered_from: since }) })}`),
    placeholderData: keepPreviousData,
  });
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.page_size)) : 1;
  return (
    <>
      <PageTitle title={t("nav.patients")}>
        {can("patients.create") && <Link to="/patients/new" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">{t("patients.new")}</Link>}
      </PageTitle>
      <Card>
        <div className="mb-4 flex flex-wrap items-end gap-4">
          <div className="min-w-64 flex-1">
            <Field label={t("patients.search")} type="search" value={search} maxLength={100}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          </div>
          {(branches.data?.length ?? 0) > 1 && (
            <Select label={t("patient.branch")} value={branch} onChange={(e) => { setBranch(e.target.value); setPage(1); }}>
              <option value="">{t("common.allBranches")}</option>
              {branches.data!.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </Select>
          )}
          <Field label={t("patients.from")} type="date" value={since} onChange={(e) => { setSince(e.target.value); setPage(1); }} />
          <Select label={t("patients.sort")} value={sort} onChange={(e) => { setSort(e.target.value); setPage(1); }}>
            <option value="name">{t("patients.sortName")}</option>
            <option value="new">{t("patients.sortNew")}</option>
            <option value="card">{t("patients.sortCard")}</option>
          </Select>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={archived} onChange={(e) => { setArchived(e.target.checked); setPage(1); }} />
            {t("patients.archived")}
          </label>
        </div>
        <ErrorNote error={list.error} onRetry={() => list.refetch()} />
        {list.isPending ? <Loading /> : list.data?.items.length === 0 ? <Empty text={t("patients.empty")} /> : list.data && (
          <>
            <div className="overflow-x-auto">
              <table className="stack w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr><th className="py-2 pr-3">{t("patients.card")}</th><th className="pr-3">{t("patient.fullName")}</th>
                    <th className="pr-3">{t("patient.phone")}</th><th className="pr-3">{t("patients.lastVisit")}</th>
                    <th className="pr-3">{t("patients.nextVisit")}</th><th>{t("patients.balance")}</th></tr>
                </thead>
                <tbody>
                  {list.data.items.map((p) => (
                    <tr key={p.id} className="border-b border-slate-100 hover:bg-brand-50">
                      <td data-label={t("patients.card")} className="py-2.5 pr-3 tabular-nums">{p.card_number}</td>
                      <td data-label={t("patient.fullName")} className="pr-3"><Link className="font-medium text-brand-700 hover:underline" to={`/patients/${p.id}`}>{fullName(p)}</Link></td>
                      <td data-label={t("patient.phone")} className="whitespace-nowrap pr-3 tabular-nums">{formatPhone(p.phone)}</td>
                      <td data-label={t("patients.lastVisit")} className="pr-3 tabular-nums">{formatDate(p.last_visit ?? null)}</td>
                      <td data-label={t("patients.nextVisit")} className="pr-3 tabular-nums">{p.next_visit ? `${formatDate(p.next_visit.slice(0, 10))} ${p.next_visit.slice(11)}` : "—"}</td>
                      <td data-label={t("patients.balance")} className={`tabular-nums ${Number(p.balance) > 0 ? "font-semibold text-red-700" : ""}`}>{p.balance == null ? "—" : money(Number(p.balance))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between text-sm text-slate-600">
              <span>{t("patients.total")}: {list.data.total}</span>
              <span className="flex items-center gap-2">
                <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("common.prev")}</Button>
                {page} / {pages}
                <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>{t("common.next")}</Button>
              </span>
            </div>
          </>
        )}
      </Card>
    </>
  );
}

const optionalPhone = z.string().refine((v) => !v.trim() || normalizePhone(v) !== null, "phone");
const schema = z.object({
  branch_id: z.string().min(1, "required"),
  last_name: z.string().trim().min(1, "required").max(100),
  first_name: z.string().trim().min(1, "required").max(100),
  middle_name: z.string().max(100),
  birth_date: z.string(),
  gender: z.enum(["", "male", "female"]),
  phone: z.string().refine((v) => normalizePhone(v) !== null, "phone"),
  address: z.string().max(500),
  phone2: optionalPhone,
  email: z.string().trim().refine((v) => !v || /^\S+@\S+\.\S+$/.test(v), "email"),
  notes: z.string().max(1000),
  emergency_contact_name: z.string().max(200),
  emergency_contact_phone: optionalPhone,
});
type FormValues = z.infer<typeof schema>;

export function PatientFormPage() {
  const { id } = useParams();
  const patient = useQuery({ queryKey: ["patient", id], queryFn: () => api<Patient>(`/patients/${id}`), enabled: !!id });
  const branches = useQuery({ queryKey: ["branches"], queryFn: () => api<Branch[]>("/branches") });
  if (branches.error || patient.error) return <ErrorNote error={branches.error ?? patient.error} />;
  if (!branches.data || (id && !patient.data)) return <Loading />;
  return <PatientForm patient={id ? patient.data : undefined} branches={branches.data} />;
}

type Candidate = { id: string; card_number: number; name: string };

function PatientForm({ patient, branches }: { patient?: Patient; branches: Branch[] }) {
  const { t } = useT();
  const { can } = useMe();
  const navigate = useNavigate();
  const permission = patient ? "patients.edit" : "patients.create";
  const options = branches.filter((b) => b.is_active && can(permission, b.id));
  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      branch_id: patient?.branch_id ?? options[0]?.id ?? "",
      last_name: patient?.last_name ?? "", first_name: patient?.first_name ?? "",
      middle_name: patient?.middle_name ?? "", birth_date: patient?.birth_date ?? "",
      gender: patient?.gender ?? "", phone: patient ? formatPhone(patient.phone) : "+998 ",
      address: patient?.address ?? "", phone2: patient?.phone2 ?? "", email: patient?.email ?? "", notes: patient?.notes ?? "", emergency_contact_name: patient?.emergency_contact_name ?? "",
      emergency_contact_phone: patient?.emergency_contact_phone ?? "",
    },
  });
  const save = useMutation({
    mutationFn: ({ values, confirm }: { values: FormValues; confirm: boolean }) => {
      const body = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v.trim() || null]));
      return patient
        ? api<Patient>(`/patients/${patient.id}`, "PUT", { ...body, version: patient.version })
        : api<Patient>("/patients", "POST", { ...body, confirm_duplicate: confirm });
    },
    onSuccess: (saved) => navigate(`/patients/${saved.id}`),
  });
  const error = save.error as ApiError | null;
  const duplicate = error?.code === "possible_duplicate"
    ? (error.details as { candidates: Candidate[]; hidden_matches: number }) : null;
  const message = (name: keyof FormValues) => {
    const found = form.formState.errors[name]?.message;
    if (!found) return undefined;
    return found === "phone" ? t("patient.badPhone") : found === "email" ? t("staff.badEmail") : t("common.required");
  };
  const field = (name: keyof FormValues, label: Key, type = "text") =>
    <Field label={t(label)} type={type} error={message(name)} {...form.register(name)} />;

  return (
    <>
      <PageTitle title={patient ? fullName(patient) : t("patients.new")} />
      <Card>
        <form noValidate onSubmit={form.handleSubmit((values) => save.mutate({ values, confirm: false }))}>
          <h2 className="mb-3 font-semibold text-navy-900">{t("form.personal")}</h2>
          <div className="grid gap-4 sm:grid-cols-3">
            {field("last_name", "patient.lastName")}
            {field("first_name", "patient.firstName")}
            {field("middle_name", "patient.middleName")}
            {field("phone", "patient.phone", "tel")}
            {field("birth_date", "patient.birthDate", "date")}
            <Select label={t("patient.gender")} {...form.register("gender")}>
              <option value="">—</option>
              <option value="male">{t("patient.male")}</option>
              <option value="female">{t("patient.female")}</option>
            </Select>
            <Select label={t("patient.branch")} {...form.register("branch_id")}>
              {options.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </Select>
          </div>
          <h2 className="mb-3 mt-6 border-t border-slate-100 pt-4 font-semibold text-navy-900">{t("form.extra")}</h2>
          <div className="grid gap-4 sm:grid-cols-3">
            {field("phone2", "patient.phone2", "tel")}
            {field("email", "patient.email", "email")}
            {field("address", "patient.address")}
            {field("emergency_contact_name", "patient.emergencyName")}
            {field("emergency_contact_phone", "patient.emergencyPhone", "tel")}
            <div className="sm:col-span-3">{field("notes", "patient.notes")}</div>
          </div>
          {duplicate ? (
            <div role="alert" className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm">
              <p className="font-medium">{t("patient.duplicate")}</p>
              <ul className="my-2 list-disc pl-5">
                {duplicate.candidates.map((c) => <li key={c.id}><Link className="text-brand-700 underline" to={`/patients/${c.id}`}>№{c.card_number} {c.name}</Link></li>)}
              </ul>
              {duplicate.hidden_matches > 0 && <p>{t("patient.duplicateHidden")} {duplicate.hidden_matches}</p>}
              <Button variant="secondary" className="mt-2" disabled={save.isPending}
                onClick={form.handleSubmit((values) => save.mutate({ values, confirm: true }))}>{t("patient.createAnyway")}</Button>
            </div>
          ) : <div className="mt-4"><ErrorNote error={save.error} /></div>}
          <div className="mt-5 flex gap-2">
            <Button type="submit" disabled={save.isPending}>{t("common.save")}</Button>
            <Button variant="secondary" onClick={() => navigate(-1)}>{t("common.cancel")}</Button>
          </div>
        </form>
      </Card>
    </>
  );
}

export function PatientProfile() {
  const { id } = useParams();
  const { t } = useT();
  const { me, can } = useMe();
  const dialog = useAsk();
  const query = useQuery({ queryKey: ["patient", id], queryFn: () => api<Patient>(`/patients/${id}`) });
  const archive = useMutation({
    mutationFn: (p: Patient) => api(`/patients/${p.id}/archive`, "POST", { archived: !p.archived_at, version: p.version }),
  });
  const [params, setParams] = useSearchParams();
  if (query.error) return <ErrorNote error={query.error} />;
  const p = query.data;
  if (!p) return <Loading />;
  const tabs: [string, Key][] = [["info", "tab.info"]];
  if (can("medical.view", p.branch_id)) tabs.push(["record", "tab.record"], ["teeth", "tab.teeth"], ["plans", "tab.plans"]);
  if (can("appointments.view")) tabs.push(["visits", "tab.visits"]);
  if (can("finance.view", p.branch_id)) tabs.push(["money", "tab.money"]);
  if (can("audit.view")) tabs.push(["activity", "tab.activity"]);
  const tab = tabs.find(([key]) => key === params.get("tab"))?.[0] ?? "info";
  const rows: [Key, string][] = [
    ["patients.card", String(p.card_number)], ["patient.phone", formatPhone(p.phone)],
    ["patient.birthDate", formatDate(p.birth_date, me.clinic.timezone)],
    ["patient.gender", p.gender ? t(`patient.${p.gender}`) : "—"], ["patient.address", p.address ?? "—"],
    ["patient.phone2", p.phone2 ? formatPhone(p.phone2) : "—"], ["patient.email", p.email ?? "—"], ["patient.notes", p.notes ?? "—"],
    ["patient.emergencyName", p.emergency_contact_name ?? "—"],
    ["patient.emergencyPhone", p.emergency_contact_phone ? formatPhone(p.emergency_contact_phone) : "—"],
  ];
  return (
    <>
      <PageTitle title={fullName(p)}>
        {can("patients.edit", p.branch_id) && <Link to={`/patients/${p.id}/edit`} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-100">{t("common.edit")}</Link>}
        {can("patients.archive", p.branch_id) && (
          <Button variant={p.archived_at ? "secondary" : "danger"} disabled={archive.isPending}
            onClick={async () => (p.archived_at || await dialog.confirm(t("patient.archiveConfirm"))) && archive.mutate(p)}>
            {t(p.archived_at ? "patient.restore" : "patient.archive")}
          </Button>
        )}
      </PageTitle>
      <ErrorNote error={archive.error} />
      <p className="-mt-3 mb-4 flex flex-wrap gap-x-4 text-sm text-slate-500">
        <span>№{p.card_number}</span><a className="hover:underline" href={`tel:${p.phone}`}>{formatPhone(p.phone)}</a>
        {p.birth_date && <span>{formatDate(p.birth_date)}</span>}{p.archived_at && <span className="font-semibold text-amber-700">{t("patients.archived")}</span>}
      </p>
      {can("medical.view", p.branch_id) && <Warnings patient={p} />}
      {/* wraps instead of scrolling so no section is ever off screen */}
      <div role="tablist" className="mb-4 flex flex-wrap gap-1 border-b border-slate-200">
        {tabs.map(([key, label]) => (
          <button key={key} role="tab" aria-selected={tab === key} onClick={() => setParams({ tab: key }, { replace: true })}
            className={`whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium sm:px-4 ${tab === key ? "border-brand-600 text-brand-700" : "border-transparent text-slate-500 hover:text-slate-900"}`}>
            {t(label)}
          </button>
        ))}
      </div>
      {tab === "record" && <><Allergies patient={p} /><div className="h-4" /><MedicalRecord patient={p} /></>}
      {tab === "teeth" && <Odontogram patient={p} />}
      {tab === "visits" && <PatientVisits patient={p} />}
      {tab === "activity" && <Activity patient={p} />}
      {tab === "plans" && <Plans patient={p} />}
      {tab === "money" && <Money patient={p} />}
      {tab === "info" && (
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <dl className="space-y-3 text-sm">
            {rows.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-4 border-b border-slate-100 pb-2">
                <dt className="text-slate-500">{t(label)}</dt><dd className="text-right font-medium">{value}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <Consents patient={p} />
        {can("appointments.manage") && <div className="lg:col-span-2"><FollowUp patient={p} /></div>}
      </div>
      )}
    </>
  );
}

function FollowUp({ patient }: { patient: Patient }) {
  const { t } = useT();
  const send = useSend();
  return (
    <Section title={t("rem.newTask")}>
      <QuickForm busy={send.isPending} error={send.error}
        fields={[{ name: "title", label: "rem.task" }, { name: "due_date", label: "rem.date", type: "date" }]}
        onSubmit={(body) => send.mutateAsync({ path: "/tasks", body: { ...body, patient_id: patient.id } })} />
      {send.isSuccess && <p role="status" className="mt-2 text-sm text-green-700">{t("common.saved")}</p>}
    </Section>
  );
}

function PatientVisits({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const list = useQuery({
    queryKey: ["appointments", "patient", patient.id],
    queryFn: () => api<Appointment[]>(`/appointments?patient_id=${patient.id}`),
  });
  return (
    <Card className="lg:col-span-2">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold">{t("cal.visits")}</h2>
        {can("appointments.manage") && !patient.archived_at && (
          <Link className="text-sm font-medium text-brand-700 underline" to={`/calendar?patient=${patient.id}`}>{t("cal.book")}</Link>
        )}
      </div>
      <ErrorNote error={list.error} />
      {list.isPending ? <Loading /> : list.data?.length === 0 ? <Empty text={t("cal.empty")} /> : (
        <ul className="divide-y divide-slate-100 text-sm">
          {list.data?.slice().reverse().map((a) => (
            <li key={a.id} className="flex flex-wrap justify-between gap-3 py-2">
              <Link className="tabular-nums text-brand-700 hover:underline" to={`/calendar?date=${a.date}`}>{formatDate(a.date)} {a.start}–{a.end}</Link>
              <span>{a.doctor_name}</span>
              <span className="text-slate-500">{t(`status.${a.status}` as Key)}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function Allergies({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const base = `/patients/${patient.id}/allergies`;
  // Each fetch is written to the audit log, so do not refetch on window focus.
  const dialog = useAsk();
  const list = useQuery({ queryKey: ["allergies", patient.id], queryFn: () => api<Allergy[]>(base), refetchOnWindowFocus: false });
  const form = useForm<{ substance: string; reaction: string }>({ defaultValues: { substance: "", reaction: "" } });
  const add = useMutation({
    mutationFn: (v: { substance: string; reaction: string }) => api(base, "POST", { substance: v.substance, reaction: v.reaction.trim() || null }),
    onSuccess: () => form.reset(),
  });
  const retract = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => api(`${base}/${id}/retract`, "POST", { reason }),
  });
  const editable = can("medical.edit", patient.branch_id);
  return (
    <Card>
      <h2 className="mb-3 font-semibold">{t("allergy.title")}</h2>
      <ErrorNote error={list.error ?? add.error ?? retract.error} />
      {list.isPending ? <Loading /> : list.data?.length === 0 ? <Empty text={t("allergy.empty")} /> : (
        <ul className="space-y-2">
          {list.data?.map((a) => (
            <li key={a.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 text-sm">
              <div>
                <p className={a.retracted_at ? "text-slate-500 line-through" : "font-medium text-red-800"}>{a.substance}{a.reaction ? ` — ${a.reaction}` : ""}</p>
                {a.retracted_at && <p className="text-xs text-slate-500">{t("allergy.retracted")}: {a.retraction_reason}</p>}
              </div>
              {editable && !a.retracted_at && (
                <Button variant="secondary" onClick={async () => {
                  const reason = await dialog.text(t("allergy.reason"));
                  if (reason && reason.length >= 3) retract.mutate({ id: a.id, reason });
                }}>{t("allergy.retract")}</Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {editable && (
        <form className="mt-4 grid gap-3 sm:grid-cols-2" noValidate onSubmit={form.handleSubmit((v) => add.mutate(v))}>
          <Field label={t("allergy.substance")} maxLength={200} error={form.formState.errors.substance && t("common.required")}
            {...form.register("substance", { validate: (v) => !!v.trim() })} />
          <Field label={t("allergy.reaction")} maxLength={500} {...form.register("reaction")} />
          <div><Button type="submit" disabled={add.isPending}>{t("common.add")}</Button></div>
        </form>
      )}
    </Card>
  );
}
