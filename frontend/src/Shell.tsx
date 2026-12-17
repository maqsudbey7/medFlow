/** App frame: sidebar on desktop; top bar, drawer and bottom tabs on phones. */
import {
  BarChart3, Bell, Building2, CalendarDays, CalendarCog, FlaskConical, LayoutDashboard, LogOut, Menu, Package,
  PanelLeftClose, PanelLeftOpen, KeyRound, ScrollText, ShieldCheck, Stethoscope, Tags, Users, UsersRound, Wallet, X, type LucideIcon,
} from "lucide-react";
import { lazy, Suspense, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./lib/api";
import { useMe } from "./lib/auth";
import { useGet } from "./kit";
import { useSelectedBranch } from "./lib/branch";
import { useT, type Key, type Lang } from "./lib/i18n";
import type { Branch } from "./lib/types";
import { GlobalSearch, Notifications, Toaster } from "./HeaderTools";
import { Loading } from "./ui";

// Each section is downloaded when first opened.
const page = <T extends string>(load: () => Promise<Record<T, ComponentType>>, name: T) =>
  lazy(async () => ({ default: (await load())[name] }));
const Dashboard = page(() => import("./pages/Dashboard"), "Dashboard");
const Calendar = page(() => import("./pages/Calendar"), "Calendar");
const Patients = page(() => import("./pages/Patients"), "Patients");
const PatientFormPage = page(() => import("./pages/Patients"), "PatientFormPage");
const PatientProfile = page(() => import("./pages/Patients"), "PatientProfile");
const Reminders = page(() => import("./pages/Insights"), "Reminders");
const Reports = page(() => import("./pages/Insights"), "Reports");
const Audit = page(() => import("./pages/Insights"), "Audit");
const Cash = page(() => import("./pages/Business"), "Cash");
const Lab = page(() => import("./pages/Business"), "Lab");
const Inventory = page(() => import("./pages/Business"), "Inventory");
const Services = page(() => import("./pages/Business"), "Services");
const Security = page(() => import("./pages/Extras"), "Security");
const Staff = page(() => import("./pages/Clinic"), "Staff");
const Branches = page(() => import("./pages/Clinic"), "Branches");
const Roles = page(() => import("./pages/Clinic"), "Roles");
const ScheduleSettings = page(() => import("./pages/ScheduleSettings"), "ScheduleSettings");

type NavItem = { to: string; label: Key; permission: string; icon: LucideIcon; page: ReactNode };

const GROUPS: { title: Key; items: NavItem[] }[] = [
  { title: "nav.group.work", items: [
    { to: "/", label: "nav.dashboard", permission: "dashboard.view", icon: LayoutDashboard, page: <Dashboard /> },
    { to: "/calendar", label: "nav.calendar", permission: "appointments.view", icon: CalendarDays, page: <Calendar /> },
    { to: "/patients", label: "nav.patients", permission: "patients.view", icon: UsersRound, page: <Patients /> },
    { to: "/reminders", label: "nav.reminders", permission: "appointments.view", icon: Bell, page: <Reminders /> },
    { to: "/cash", label: "nav.cash", permission: "finance.view", icon: Wallet, page: <Cash /> },
    { to: "/lab", label: "nav.lab", permission: "lab.view", icon: FlaskConical, page: <Lab /> },
    { to: "/inventory", label: "nav.inventory", permission: "inventory.view", icon: Package, page: <Inventory /> },
  ] },
  { title: "nav.group.manage", items: [
    { to: "/reports", label: "nav.reports", permission: "reports.view", icon: BarChart3, page: <Reports /> },
    { to: "/services", label: "nav.services", permission: "services.view", icon: Tags, page: <Services /> },
    { to: "/staff", label: "nav.staff", permission: "users.view", icon: Users, page: <Staff /> },
  ] },
  { title: "nav.group.setup", items: [
    { to: "/schedule", label: "nav.schedule", permission: "schedule.manage", icon: CalendarCog, page: <ScheduleSettings /> },
    { to: "/branches", label: "nav.branches", permission: "branches.view", icon: Building2, page: <Branches /> },
    { to: "/roles", label: "nav.roles", permission: "roles.manage", icon: ShieldCheck, page: <Roles /> },
    { to: "/audit", label: "nav.audit", permission: "audit.view", icon: ScrollText, page: <Audit /> },
    { to: "/security", label: "nav.security", permission: "", icon: KeyRound, page: <Security /> },
  ] },
];

export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-teal-400 text-white shadow-md">
        <Stethoscope size={20} aria-hidden />
      </span>
      <span className="text-lg font-bold tracking-tight">MedFlow</span>
    </span>
  );
}

export function LangSwitch() {
  const { lang, setLang } = useT();
  return (
    <div className="flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold" role="group" aria-label="Language">
      {(["uz", "ru"] as Lang[]).map((l) => (
        <button key={l} onClick={() => setLang(l)} aria-pressed={lang === l}
          className={`rounded-md px-2.5 py-1 uppercase ${lang === l ? "bg-white text-brand-700 shadow-sm" : "text-slate-500"}`}>{l}</button>
      ))}
    </div>
  );
}

export function Shell() {
  const { t } = useT();
  const { me, can } = useMe();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const { branch, setBranch } = useSelectedBranch();
  const branches = useGet<Branch[]>("/branches", can("branches.view"));
  const [mini, setMini] = useState(() => localStorage.getItem("medflow.mini") === "1");
  useEffect(() => localStorage.setItem("medflow.mini", mini ? "1" : "0"), [mini]);
  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [pathname]);
  const logout = async () => {
    await api("/auth/logout", "POST").catch(() => {});
    window.location.assign("/");
  };
  const groups = GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => !i.permission || can(i.permission)) })).filter((g) => g.items.length);
  const items = groups.flatMap((g) => g.items);
  const tabs = items.slice(0, 4);
  const guard = (permission: string, page: ReactNode) =>
    !permission || can(permission) ? page : <Navigate to={items[0]?.to ?? "/"} replace />;
  const initials = me.user.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();

  return (
    <div className="min-h-screen lg:flex">
      {open && <button aria-label={t("cal.close")} className="fixed inset-0 z-30 bg-navy-900/60 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-navy-900 text-white transition-transform lg:sticky lg:top-0 lg:h-screen lg:shrink-0 lg:translate-x-0 ${mini ? "lg:w-[4.5rem]" : "lg:w-60"} ${open ? "translate-x-0" : "invisible -translate-x-full lg:visible"}`}>
        <div className="flex items-center justify-between px-5 pb-2 pt-5">
          <span className={mini ? "lg:hidden" : ""}><Logo /></span>
          <button className="hidden rounded-lg p-2 text-slate-400 hover:bg-navy-800 hover:text-white lg:block" aria-label={t("nav.collapse")} aria-pressed={mini} onClick={() => setMini(!mini)}>
            {mini ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
          </button>
          <button className="rounded-lg p-2 hover:bg-navy-800 lg:hidden" aria-label={t("cal.close")} onClick={() => setOpen(false)}><X size={20} /></button>
        </div>
        <p className={`truncate px-5 text-xs text-slate-400 ${mini ? "lg:invisible" : ""}`}>{me.clinic.name}</p>
        {(branches.data?.length ?? 0) > 1 && (
          <select aria-label={t("patient.branch")} value={branch} onChange={(e) => setBranch(e.target.value)}
            className={`mx-3 mt-2 rounded-lg border border-navy-800 bg-navy-800 px-2 py-2 text-sm text-white ${mini ? "lg:hidden" : ""}`}>
            <option value="">{t("common.allBranches")}</option>
            {branches.data!.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        )}
        <nav className="mt-2 flex-1 overflow-y-auto px-3 pb-4">
          {groups.map((group) => (
            <div key={group.title} className="mt-3 space-y-0.5">
              <p className={`px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500 ${mini ? "lg:invisible lg:h-2" : ""}`}>{t(group.title)}</p>
              {group.items.map(({ to, label, icon: Icon }) => (
                <NavLink key={to} to={to} end={to === "/"} title={t(label)}
                  className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${isActive ? "bg-gradient-to-r from-brand-600 to-brand-500 font-semibold shadow-md" : "text-slate-300 hover:bg-navy-800 hover:text-white"}`}>
                  <Icon size={18} aria-hidden className="shrink-0" /><span className={mini ? "lg:sr-only" : "truncate"}>{t(label)}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="flex items-center gap-3 border-t border-navy-800 px-4 py-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-600 text-sm font-bold" aria-hidden>{initials}</span>
          <span className={`min-w-0 flex-1 ${mini ? "lg:hidden" : ""}`}><span className="block truncate text-sm font-medium">{me.user.full_name}</span><span className="block truncate text-xs text-slate-400">{me.user.email}</span></span>
          <button className={`rounded-lg p-2 text-slate-400 hover:bg-navy-800 hover:text-white ${mini ? "lg:hidden" : ""}`} aria-label={t("nav.logout")} onClick={logout}><LogOut size={18} /></button>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-slate-200/70 bg-white/90 px-4 py-2.5 backdrop-blur">
          <button className="rounded-lg p-2 hover:bg-slate-100 lg:hidden" aria-label={t("nav.menu")} aria-expanded={open} onClick={() => setOpen(true)}><Menu size={22} /></button>
          <p className="hidden shrink-0 text-sm font-semibold text-navy-900 xl:block">
            {t((items.find((i) => i.to === "/" + pathname.split("/")[1]) ?? items[0])?.label ?? "nav.dashboard")}
          </p>
          {can("patients.view") ? <GlobalSearch /> : <span className="flex-1" />}
          <div className="ml-auto flex shrink-0 items-center gap-1 sm:gap-2">
            {can("dashboard.view") && <Notifications />}
            <LangSwitch />
            <button className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 lg:hidden" aria-label={t("nav.logout")} onClick={logout}><LogOut size={16} aria-hidden /></button>
          </div>
        </header>
        <main className="mx-auto max-w-7xl p-4 pb-24 sm:p-6 lg:pb-8">
          <Suspense fallback={<Loading />}>
          <Routes>
            {GROUPS.flatMap((g) => g.items).map((i) => <Route key={i.to} path={i.to} element={guard(i.permission, i.page)} />)}
            <Route path="/patients/new" element={guard("patients.create", <PatientFormPage />)} />
            <Route path="/patients/:id" element={guard("patients.view", <PatientProfile />)} />
            <Route path="/patients/:id/edit" element={guard("patients.edit", <PatientFormPage />)} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          </Suspense>
        </main>
        <Toaster />
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden">
        {tabs.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `flex min-w-0 flex-1 flex-col items-center gap-0.5 py-2 text-[11px] ${isActive ? "font-semibold text-brand-700" : "text-slate-500"}`}>
            <Icon size={21} aria-hidden /><span className="max-w-full truncate px-1">{t(label)}</span>
          </NavLink>
        ))}
        <button className="flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] text-slate-500" onClick={() => setOpen(true)}>
          <Menu size={21} aria-hidden />{t("nav.more")}
        </button>
      </nav>
    </div>
  );
}
