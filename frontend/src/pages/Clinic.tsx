import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { CalendarDays, CalendarX2, TrendingUp, UserPlus, UsersRound, UserX, type LucideIcon } from "lucide-react";
import { useAsk, useSend } from "../kit";
import { api, ApiError } from "../lib/api";
import { useMe } from "../lib/auth";
import { formatPhone } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Branch, Role, StaffUser } from "../lib/types";
import { Button, Card, Empty, ErrorNote, Field, Loading, PageTitle, Select } from "../ui";

const useBranches = () => useQuery({ queryKey: ["branches"], queryFn: () => api<Branch[]>("/branches") });
const useRoles = () => useQuery({ queryKey: ["roles"], queryFn: () => api<Role[]>("/roles") });

const TILE: Partial<Record<Key, [LucideIcon, string]>> = {
  "dash.visits": [CalendarDays, "bg-brand-50 text-brand-700"], "dash.cancelled": [CalendarX2, "bg-amber-100 text-amber-700"],
  "dash.noShow": [UserX, "bg-red-100 text-red-700"], "dash.total": [UsersRound, "bg-teal-100 text-teal-700"],
  "dash.today": [UserPlus, "bg-green-100 text-green-700"], "dash.month": [TrendingUp, "bg-violet-100 text-violet-700"],
};

export function Dashboard() {
  const { t } = useT();
  const data = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api<{
      patients: { total: number; new_today: number; new_this_month: number } | null;
      appointments: { today: number; cancelled: number; no_show: number } | null;
    }>("/dashboard"),
  });
  if (data.error) return <ErrorNote error={data.error} onRetry={() => data.refetch()} />;
  if (!data.data) return <Loading />;
  const { patients, appointments } = data.data;
  const stats: [Key, number][] = [
    ...(appointments ? [["dash.visits", appointments.today], ["dash.cancelled", appointments.cancelled], ["dash.noShow", appointments.no_show]] as [Key, number][] : []),
    ...(patients ? [["dash.total", patients.total], ["dash.today", patients.new_today], ["dash.month", patients.new_this_month]] as [Key, number][] : []),
  ];
  return (
    <>
      <PageTitle title={t("nav.dashboard")} />
      {stats.length === 0 ? <Empty text={t("dash.empty")} /> : (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
          {stats.map(([key, value]) => {
            const [Icon, tone] = TILE[key] ?? [UsersRound, "bg-brand-50 text-brand-700"];
            return (
              <Card key={key}>
                <span className={`mb-3 flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}><Icon size={20} aria-hidden /></span>
                <p className="text-3xl font-bold text-navy-900 tabular-nums">{value}</p>
                <p className="mt-1 text-sm text-slate-500">{t(key)}</p>
              </Card>
            );
          })}
        </div>
      )}
    </>
  );
}

type NewStaff = { full_name: string; email: string; password: string; role_id: string; branch_id: string };

export function Staff() {
  const { t, lang } = useT();
  const { me, can } = useMe();
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<StaffUser[]>("/users") });
  const roles = useRoles();
  const branches = useBranches();
  const [open, setOpen] = useState(false);
  const form = useForm<NewStaff>({ defaultValues: { full_name: "", email: "", password: "", role_id: "", branch_id: "" } });
  const create = useMutation({
    mutationFn: ({ role_id, branch_id, ...rest }: NewStaff) =>
      api("/users", "POST", { ...rest, assignments: [{ role_id, branch_id: branch_id || null }] }),
    onSuccess: () => { form.reset(); setOpen(false); },
  });
  const status = useMutation({
    mutationFn: (u: StaffUser) => api(`/users/${u.id}/status`, "PUT", { is_active: !u.is_active }),
  });
  const change = useSend();
  const dialog = useAsk();
  const roleName = (id: string) => roles.data?.find((r) => r.id === id)?.[`name_${lang}`] ?? "";
  const branchName = (id: string | null) => id ? branches.data?.find((b) => b.id === id)?.name ?? "" : t("common.allBranches");
  const { errors } = form.formState;
  return (
    <>
      <PageTitle title={t("nav.staff")}>
        {can("users.manage") && <Button onClick={() => setOpen(!open)} aria-expanded={open}>{t("staff.new")}</Button>}
      </PageTitle>
      {open && (
        <Card className="mb-5">
          <form className="grid gap-4 sm:grid-cols-3" noValidate onSubmit={form.handleSubmit((v) => create.mutate(v))}>
            <Field label={t("staff.name")} error={errors.full_name && t("common.required")} {...form.register("full_name", { validate: (v) => !!v.trim() })} />
            <Field label={t("login.email")} type="email" autoComplete="off" error={errors.email ? t("common.required") : (create.error as ApiError | null)?.details.fields && "email" in ((create.error as ApiError).details.fields as object) ? t("staff.badEmail") : undefined} {...form.register("email", { required: true, pattern: /^\S+@\S+\.\S+$/ })} />
            <Field label={t("staff.tempPassword")} type="password" autoComplete="new-password" error={errors.password && t("password.short")} {...form.register("password", { required: true, minLength: 10 })} />
            <Select label={t("staff.role")} aria-invalid={!!errors.role_id} {...form.register("role_id", { required: true })}>
              <option value="">—</option>
              {roles.data?.map((r) => <option key={r.id} value={r.id}>{r[`name_${lang}`]}</option>)}
            </Select>
            <Select label={t("patient.branch")} {...form.register("branch_id")}>
              <option value="">{t("common.allBranches")}</option>
              {branches.data?.filter((b) => b.is_active).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </Select>
            <div className="self-end"><Button type="submit" disabled={create.isPending}>{t("common.save")}</Button></div>
            {errors.role_id && <p role="alert" className="text-xs text-red-700">{t("staff.role")}: {t("common.required")}</p>}
            <div className="sm:col-span-3"><ErrorNote error={create.error} /></div>
          </form>
        </Card>
      )}
      <Card>
        <ErrorNote error={users.error ?? roles.error ?? status.error ?? change.error} />
        {users.isPending ? <Loading /> : (
          <ul className="divide-y divide-slate-100">
            {users.data?.map((u) => (
              <li key={u.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <p className="font-medium">{u.full_name} {!u.is_active && <span className="rounded bg-slate-200 px-2 py-0.5 text-xs">{t("common.inactive")}</span>}</p>
                  <p className="text-slate-500">{u.email}</p>
                </div>
                <p className="text-slate-600">{u.assignments.map((a) => `${roleName(a.role_id)} · ${branchName(a.branch_id)}`).join(", ")}</p>
                {can("users.manage") && u.id !== me.user.id && (
                  <div className="flex flex-wrap items-center gap-2">
                    <select aria-label={`${u.full_name}: ${t("staff.changeRole")}`} className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
                      value="" onChange={(e) => e.target.value && change.mutate({ path: `/users/${u.id}/roles`, method: "PUT",
                        body: { assignments: [{ role_id: e.target.value, branch_id: u.assignments[0]?.branch_id ?? null }] } })}>
                      <option value="">{t("staff.changeRole")}</option>
                      {roles.data?.map((r) => <option key={r.id} value={r.id}>{r[`name_${lang}`]}</option>)}
                    </select>
                    <Button variant="secondary" onClick={async () => {
                      const password = await dialog.text(t("staff.resetPrompt"), "", "password");
                      if (password) change.mutate({ path: `/users/${u.id}/password`, body: { password } });
                    }}>{t("staff.resetPassword")}</Button>
                  <Button variant={u.is_active ? "danger" : "secondary"} disabled={status.isPending}
                    onClick={async () => (!u.is_active || await dialog.confirm(t("staff.deactivateConfirm"))) && status.mutate(u)}>
                    {t(u.is_active ? "staff.deactivate" : "staff.activate")}
                  </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

type NewBranch = { name: string; address: string; phone: string };

export function Branches() {
  const { t } = useT();
  const { me, can } = useMe();
  const branches = useBranches();
  const form = useForm<NewBranch>({ defaultValues: { name: "", address: "", phone: "" } });
  const create = useMutation({
    mutationFn: (v: NewBranch) =>
      api("/branches", "POST", { name: v.name, address: v.address.trim() || null, phone: v.phone.trim() || null }),
    onSuccess: () => form.reset(),
  });
  const edit = useSend();
  const dialog = useAsk();
  const clinicWide = can("branches.manage") && me.permissions["branches.manage"] === null;
  return (
    <>
      <PageTitle title={t("nav.branches")} />
      <Card className="mb-5">
        <ErrorNote error={branches.error ?? edit.error} onRetry={() => branches.refetch()} />
        {branches.isPending ? <Loading /> : (
          <ul className="divide-y divide-slate-100">
            {branches.data?.map((b) => (
              <li key={b.id} className="flex flex-wrap justify-between gap-3 py-3 text-sm">
                <span className="font-medium">{b.name}</span>
                <span className="text-slate-500">{[b.address, b.phone && formatPhone(b.phone)].filter(Boolean).join(" · ")}</span>
                <span className="text-slate-500">{t(b.is_active ? "common.active" : "common.inactive")}</span>
                {clinicWide && <Button variant="secondary" onClick={async () => {
                  const name = await dialog.text(t("branch.name"), b.name);
                  if (!name) return;
                  const address = await dialog.text(t("patient.address"), b.address ?? "");
                  if (address === null) return;
                  edit.mutate({ path: `/branches/${b.id}`, method: "PUT", body: { name, address: address.trim() || null, phone: b.phone, is_active: b.is_active } });
                }}>{t("common.edit")}</Button>}
              </li>
            ))}
          </ul>
        )}
      </Card>
      {clinicWide && (
        <Card>
          <h2 className="mb-3 font-semibold">{t("branch.new")}</h2>
          <form className="grid gap-4 sm:grid-cols-3" noValidate onSubmit={form.handleSubmit((v) => create.mutate(v))}>
            <Field label={t("branch.name")} error={form.formState.errors.name && t("common.required")} {...form.register("name", { validate: (v) => !!v.trim() })} />
            <Field label={t("patient.address")} {...form.register("address")} />
            <Field label={t("patient.phone")} type="tel" {...form.register("phone")} />
            <div><Button type="submit" disabled={create.isPending}>{t("common.add")}</Button></div>
            <div className="sm:col-span-3"><ErrorNote error={create.error} /></div>
          </form>
        </Card>
      )}
    </>
  );
}

export function Roles() {
  const { t, lang } = useT();
  const roles = useRoles();
  const save = useMutation({
    mutationFn: ({ id, permissions }: { id: string; permissions: string[] }) => api(`/roles/${id}/permissions`, "PUT", { permissions }),
  });
  if (roles.error) return <ErrorNote error={roles.error} />;
  if (!roles.data) return <Loading />;
  const all = roles.data.find((r) => r.code === "owner")?.permissions ?? [];
  return (
    <>
      <PageTitle title={t("nav.roles")} />
      <p className="mb-3 text-sm text-slate-600">{t("roles.hint")}</p>
      <ErrorNote error={save.error} />
      <div className="grid gap-4 md:grid-cols-2">
        {roles.data.map((role) => (
          <Card key={role.id}>
            <h2 className="mb-2 font-semibold">{role[`name_${lang}`]}</h2>
            <fieldset disabled={role.code === "owner" || save.isPending} className="space-y-1 disabled:opacity-60">
              {all.map((code) => (
                <label key={code} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={role.permissions.includes(code)}
                    onChange={(e) => save.mutate({ id: role.id, permissions: e.target.checked ? [...role.permissions, code] : role.permissions.filter((p) => p !== code) })} />
                  {t(`perm.${code}` as Key)}
                </label>
              ))}
            </fieldset>
          </Card>
        ))}
      </div>
    </>
  );
}
