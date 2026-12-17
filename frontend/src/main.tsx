import { MutationCache, QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import "./index.css";
import { api, ApiError, setCsrfToken } from "./lib/api";
import { MeContext, useMe } from "./lib/auth";
import { LangContext, useT, type Key, type Lang } from "./lib/i18n";
import type { Me } from "./lib/types";
import { ChangePassword, Login } from "./pages/Auth";
import { Calendar } from "./pages/Calendar";
import { ScheduleSettings } from "./pages/ScheduleSettings";
import { Cash, Inventory, Lab, Services } from "./pages/Business";
import { Audit, Reminders, Reports } from "./pages/Insights";
import { Branches, Dashboard, Roles, Staff } from "./pages/Clinic";
import { PatientFormPage, PatientProfile, Patients } from "./pages/Patients";
import { Button, ErrorNote, Loading } from "./ui";

const queryClient: QueryClient = new QueryClient({
  defaultOptions: { queries: { retry: (count, error) => count < 2 && (error as ApiError).status === 0 } },
  mutationCache: new MutationCache({ onSuccess: () => queryClient.invalidateQueries() }),
});

type NavItem = { to: string; label: Key; permission: string; page: React.ReactNode };

const GROUPS: { title: Key; items: NavItem[] }[] = [
  { title: "nav.group.work", items: [
    { to: "/", label: "nav.dashboard", permission: "dashboard.view", page: <Dashboard /> },
    { to: "/calendar", label: "nav.calendar", permission: "appointments.view", page: <Calendar /> },
    { to: "/patients", label: "nav.patients", permission: "patients.view", page: <Patients /> },
    { to: "/reminders", label: "nav.reminders", permission: "appointments.view", page: <Reminders /> },
    { to: "/cash", label: "nav.cash", permission: "finance.view", page: <Cash /> },
    { to: "/lab", label: "nav.lab", permission: "lab.view", page: <Lab /> },
    { to: "/inventory", label: "nav.inventory", permission: "inventory.view", page: <Inventory /> },
  ] },
  { title: "nav.group.manage", items: [
    { to: "/reports", label: "nav.reports", permission: "reports.view", page: <Reports /> },
    { to: "/services", label: "nav.services", permission: "services.view", page: <Services /> },
    { to: "/staff", label: "nav.staff", permission: "users.view", page: <Staff /> },
  ] },
  { title: "nav.group.setup", items: [
    { to: "/schedule", label: "nav.schedule", permission: "schedule.manage", page: <ScheduleSettings /> },
    { to: "/branches", label: "nav.branches", permission: "branches.view", page: <Branches /> },
    { to: "/roles", label: "nav.roles", permission: "roles.manage", page: <Roles /> },
    { to: "/audit", label: "nav.audit", permission: "audit.view", page: <Audit /> },
  ] },
];

function LangSwitch() {
  const { lang, setLang } = useT();
  return (
    <div className="flex gap-1 text-xs" role="group" aria-label="Language">
      {(["uz", "ru"] as Lang[]).map((l) => (
        <button key={l} onClick={() => setLang(l)} aria-pressed={lang === l}
          className={`rounded px-2 py-1 uppercase ${lang === l ? "bg-brand-600 text-white" : "bg-slate-200 text-slate-700"}`}>{l}</button>
      ))}
    </div>
  );
}

function Shell() {
  const { t } = useT();
  const { me, can } = useMe();
  const logout = async () => {
    await api("/auth/logout", "POST").catch(() => {});
    window.location.assign("/");
  };
  const groups = GROUPS.map((g) => ({ ...g, items: g.items.filter((item) => can(item.permission)) })).filter((g) => g.items.length);
  const items = groups.flatMap((g) => g.items);
  const guard = (permission: string, page: React.ReactNode) =>
    can(permission) ? page : <Navigate to={items[0]?.to ?? "/"} replace />;
  return (
    <div className="min-h-screen md:flex">
      <aside className="bg-navy-900 text-white md:w-60 md:shrink-0">
        <div className="px-5 py-4">
          <p className="text-lg font-semibold">MedFlow</p>
          <p className="text-xs text-slate-300">{me.clinic.name}</p>
        </div>
        <nav className="flex flex-wrap gap-1 px-3 pb-3 md:flex-col md:flex-nowrap">
          {groups.map((group) => (
            <div key={group.title} className="contents md:flex md:flex-col md:gap-1">
              <p className="hidden px-3 pb-1 pt-3 text-xs uppercase tracking-wide text-slate-400 md:block">{t(group.title)}</p>
              {group.items.map((item) => (
                <NavLink key={item.to} to={item.to} end={item.to === "/"}
                  className={({ isActive }) => `whitespace-nowrap rounded-lg px-3 py-2 text-sm ${isActive ? "bg-navy-800 font-medium" : "text-slate-300 hover:bg-navy-800"}`}>
                  {t(item.label)}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-end gap-3 border-b border-slate-200 bg-white px-5 py-3">
          <LangSwitch />
          <span className="text-sm text-slate-600">{me.user.full_name}</span>
          <Button variant="secondary" onClick={logout}>{t("nav.logout")}</Button>
        </div>
        <main className="mx-auto max-w-6xl p-5">
          <Routes>
            {GROUPS.flatMap((g) => g.items).map((item) => <Route key={item.to} path={item.to} element={guard(item.permission, item.page)} />)}
            <Route path="/patients/new" element={guard("patients.create", <PatientFormPage />)} />
            <Route path="/patients/:id" element={guard("patients.view", <PatientProfile />)} />
            <Route path="/patients/:id/edit" element={guard("patients.edit", <PatientFormPage />)} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

function Session() {
  const client = useQueryClient();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const data = await api<Me>("/auth/me");
      setCsrfToken(data.csrf_token);
      return data;
    },
  });
  useEffect(() => {
    const onExpired = () => window.location.assign("/");
    window.addEventListener("medflow:unauthorized", onExpired);
    return () => window.removeEventListener("medflow:unauthorized", onExpired);
  }, []);

  if (me.isPending) return <div className="mx-auto max-w-md p-10"><Loading /></div>;
  if ((me.error as ApiError | null)?.status === 401)
    return <Login onDone={() => client.resetQueries({ queryKey: ["me"] })} />;
  if (!me.data) return <div className="mx-auto max-w-md p-10"><ErrorNote error={me.error} onRetry={() => me.refetch()} /></div>;
  return (
    <MeContext.Provider value={me.data}>
      {me.data.user.must_change_password ? <ChangePassword /> : <Shell />}
    </MeContext.Provider>
  );
}

function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("medflow.lang") === "ru" ? "ru" : "uz"));
  useEffect(() => { localStorage.setItem("medflow.lang", lang); document.documentElement.lang = lang; }, [lang]);
  return (
    <LangContext.Provider value={{ lang, setLang }}>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter><Session /></BrowserRouter>
      </QueryClientProvider>
    </LangContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
