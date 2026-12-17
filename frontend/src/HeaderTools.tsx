/** Global patient search, notification bell and the "saved" toast. */
import { Bell, CheckCircle2, Search } from "lucide-react";
import { useDeferredValue, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useGet } from "./kit";
import { formatPhone } from "./lib/format";
import { useT } from "./lib/i18n";
import type { Page, Patient } from "./lib/types";
import type { Overview } from "./pages/Dashboard";

export function GlobalSearch() {
  const { t } = useT();
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const q = useDeferredValue(text.trim());
  const found = useGet<Page<Patient>>(`/patients?${new URLSearchParams({ q, page_size: "6" })}`, q.length >= 2);
  const open = (id: string) => { setText(""); navigate(`/patients/${id}`); };
  return (
    <div className="relative min-w-0 max-w-md flex-1" onKeyDown={(e) => e.key === "Escape" && setText("")}>
      <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden />
      <input type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder={t("nav.search")} aria-label={t("nav.search")} maxLength={100}
        className="h-10 w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm focus:bg-white" />
      {q.length >= 2 && found.data && (
        <ul className="absolute inset-x-0 top-12 z-40 min-w-64 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
          {found.data.items.map((p) => (
            <li key={p.id}>
              <button className="flex w-full justify-between gap-3 px-3 py-2.5 text-left text-sm hover:bg-brand-50" onClick={() => open(p.id)}>
                <span className="truncate font-medium">{p.last_name} {p.first_name}</span><span className="whitespace-nowrap text-slate-500">{formatPhone(p.phone)}</span>
              </button>
            </li>
          ))}
          {found.data.items.length === 0 && <li className="px-3 py-2.5 text-sm text-slate-500">{t("patients.empty")}</li>}
        </ul>
      )}
    </div>
  );
}

export function Notifications() {
  const { t } = useT();
  const [open, setOpen] = useState(false);
  const data = useGet<Overview>("/dashboard");
  const d = data.data;
  const items = [
    ...(d?.tasks?.length ? [{ to: "/reminders", label: t("dash.tasks"), count: d.tasks.length }] : []),
    ...(d?.low_stock?.length ? [{ to: "/inventory", label: t("dash.lowStock"), count: d.low_stock.length }] : []),
    ...(d?.lab?.some((o) => o.late) ? [{ to: "/lab", label: t("lab.late"), count: d.lab.filter((o) => o.late).length }] : []),
  ];
  return (
    <div className="relative">
      <button className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100" aria-label={t("nav.notifications")} aria-expanded={open} onClick={() => setOpen(!open)}>
        <Bell size={20} aria-hidden />
        {items.length > 0 && <span className="absolute right-1 top-1 h-2.5 w-2.5 rounded-full bg-red-600" />}
      </button>
      {open && (
        <div className="fixed inset-x-3 top-16 z-40 rounded-xl border border-slate-200 bg-white p-2 shadow-xl sm:absolute sm:inset-x-auto sm:right-0 sm:top-12 sm:w-72">
          {items.length === 0 ? <p className="p-3 text-sm text-slate-500">{t("rem.none")}</p> : items.map((i) => (
            <Link key={i.to} to={i.to} onClick={() => setOpen(false)} className="flex justify-between rounded-lg px-3 py-2.5 text-sm hover:bg-brand-50">
              <span>{i.label}</span><span className="font-bold">{i.count}</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function Toaster() {
  const { t } = useT();
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    let timer = 0;
    const show = () => { setVisible(true); clearTimeout(timer); timer = window.setTimeout(() => setVisible(false), 2200); };
    window.addEventListener("medflow:saved", show);
    return () => { window.removeEventListener("medflow:saved", show); clearTimeout(timer); };
  }, []);
  return (
    <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex justify-center lg:bottom-6">
      {visible && <p className="flex items-center gap-2 rounded-full bg-navy-900 px-4 py-2 text-sm font-medium text-white shadow-lg"><CheckCircle2 size={16} className="text-green-400" aria-hidden />{t("common.savedToast")}</p>}
    </div>
  );
}
