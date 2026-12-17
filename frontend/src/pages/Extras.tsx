/** Patient files, waitlist, branch prices, purchasing and two-factor sign-in. */
import { useMutation } from "@tanstack/react-query";
import { FileText, Upload } from "lucide-react";
import { useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { Badge, QuickForm, Ready, Section, Table, useAsk, useGet, useMoney, useSend } from "../kit";
import { ApiError, csrfHeader } from "../lib/api";
import { useMe } from "../lib/auth";
import { formatDate, formatPhone } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Branch, Page, Patient } from "../lib/types";
import { Button, Empty, ErrorNote, Field, PageTitle, Select } from "../ui";

const MAX = 5 * 1024 * 1024;
type Stored = { id: string; category: string; file_name: string; content_type: string; size: number; created_at: string; author: string };
const CATEGORIES = ["xray", "photo", "document"] as const;

export function Files({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const ask = useAsk();
  const send = useSend();
  const editable = can("medical.edit", patient.branch_id);
  const list = useGet<Stored[]>(`/patients/${patient.id}/files`);
  const [category, setCategory] = useState<(typeof CATEGORIES)[number]>("xray");
  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      for (const file of files) {
        if (file.size > MAX) throw new ApiError(413, "file_too_large", {});
        const response = await fetch(`/api/v1/patients/${patient.id}/files?${new URLSearchParams({ name: file.name, category })}`,
          { method: "POST", headers: csrfHeader(), body: file, credentials: "same-origin" });
        if (!response.ok) throw new ApiError(response.status, (await response.json().catch(() => null))?.error?.code ?? "internal_error", {});
      }
    },
  });
  const drop = (e: DragEvent) => { e.preventDefault(); if (editable && e.dataTransfer.files.length) upload.mutate([...e.dataTransfer.files]); };
  return (
    <Ready queries={[list]}>{() => (
      <Section title={t("tab.files")}>
        {editable && (
          <div onDragOver={(e) => e.preventDefault()} onDrop={drop} className="mb-4 rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-5 text-center">
            <div className="mx-auto mb-3 max-w-xs text-left">
              <Select label={t("svc.category")} value={category} onChange={(e) => setCategory(e.target.value as typeof category)}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{t(`files.${c}`)}</option>)}
              </Select>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
              <Upload size={16} aria-hidden />{upload.isPending ? t("common.loading") : t("files.choose")}
              <input type="file" multiple accept="image/jpeg,image/png,image/webp,application/pdf" className="sr-only" disabled={upload.isPending}
                onChange={(e) => { if (e.target.files?.length) upload.mutate([...e.target.files]); e.target.value = ""; }} />
            </label>
            <p className="mt-2 text-xs text-slate-500">{t("files.hint")}</p>
          </div>
        )}
        <ErrorNote error={upload.error ?? send.error} />
        {list.data!.length === 0 ? <Empty text={t("files.none")} /> : (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {list.data!.map((f) => (
              <li key={f.id} className="overflow-hidden rounded-xl border border-slate-200 text-sm">
                <a href={`/api/v1/files/${f.id}`} target="_blank" rel="noreferrer" className="flex h-32 items-center justify-center bg-slate-100">
                  {f.content_type.startsWith("image/") ? <img src={`/api/v1/files/${f.id}`} alt={f.file_name} loading="lazy" className="h-full w-full object-cover" /> : <FileText size={36} className="text-slate-400" aria-hidden />}
                </a>
                <div className="space-y-1 p-2">
                  <p className="truncate font-medium" title={f.file_name}>{f.file_name}</p>
                  <p className="text-xs text-slate-500">{t(`files.${f.category}` as Key)} · {Math.ceil(f.size / 1024)} KB · {formatDate(f.created_at)}</p>
                  {editable && <button className="text-xs text-slate-500 underline" onClick={async () => {
                    const reason = await ask.text(t("pay.reason"));
                    if (reason && reason.length >= 3) send.mutate({ path: `/files/${f.id}/archive`, body: { reason } });
                  }}>{t("patient.archive")}</button>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>
    )}</Ready>
  );
}

type Waiting = { id: string; patient_id: string; branch_id: string; patient: string; phone: string; note: string | null; from_date: string };

export function Waitlist({ branchId }: { branchId: string }) {
  const { t } = useT();
  const { can } = useMe();
  const list = useGet<Waiting[]>("/waitlist");
  const send = useSend();
  const [search, setSearch] = useState("");
  const found = useGet<Page<Patient>>(`/patients?${new URLSearchParams({ q: search, page_size: "8" })}`, search.trim().length >= 2);
  const manage = can("appointments.manage", branchId);
  return (
    <Section title={`${t("wait.title")} (${list.data?.length ?? 0})`}>
      <ErrorNote error={list.error ?? send.error} />
      <ul className="divide-y divide-slate-100 text-sm">
        {list.data?.filter((w) => w.branch_id === branchId).map((w) => (
          <li key={w.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <span><Link className="font-medium hover:underline" to={`/patients/${w.patient_id}`}>{w.patient}</Link> · <a href={`tel:${w.phone}`}>{formatPhone(w.phone)}</a>
              <span className="block text-xs text-slate-500">{formatDate(w.from_date)}{w.note ? ` · ${w.note}` : ""}</span></span>
            {manage && <span className="flex gap-1">
              <Button variant="secondary" onClick={() => send.mutate({ path: `/waitlist/${w.id}/status`, body: { status: "booked" } })}>{t("wait.booked")}</Button>
              <Button variant="secondary" onClick={() => send.mutate({ path: `/waitlist/${w.id}/status`, body: { status: "removed" } })}>{t("set.remove")}</Button>
            </span>}
          </li>
        ))}
      </ul>
      {manage && (
        <div className="mt-3 space-y-3 border-t border-slate-100 pt-3">
          <Field label={t("cal.findPatient")} value={search} onChange={(e) => setSearch(e.target.value)} />
          {!!found.data?.items.length && (
            <QuickForm key={search} busy={send.isPending}
              fields={[
                { name: "patient_id", label: "cal.patient", options: found.data.items.map((p) => [p.id, `${p.last_name} ${p.first_name}`]) },
                { name: "from_date", label: "rem.date", type: "date" },
                { name: "note", label: "cal.note", optional: true },
              ]}
              onSubmit={(body) => send.mutateAsync({ path: "/waitlist", body: { ...body, branch_id: branchId } }).then(() => setSearch(""))} />
          )}
        </div>
      )}
    </Section>
  );
}

export function BranchPrices({ services }: { services: { id: string; name: string }[] }) {
  const { t } = useT();
  const money = useMoney();
  const { can } = useMe();
  const list = useGet<{ id: string; service: string; branch: string; price: number; valid_from: string }[]>("/branch-prices");
  const branches = useGet<Branch[]>("/branches");
  const send = useSend();
  return (
    <Section title={t("price.branch")}>
      <Table empty={t("rem.none")} head={[t("plan.service"), t("patient.branch"), t("svc.price"), t("price.from")]}
        rows={(list.data ?? []).map((p) => [p.service, p.branch, money(Number(p.price)), formatDate(p.valid_from)])} />
      {can("services.manage") && (
        <div className="mt-3"><QuickForm busy={send.isPending} error={send.error}
          fields={[
            { name: "service_id", label: "plan.service", options: services.map((s) => [s.id, s.name]) },
            { name: "branch_id", label: "patient.branch", options: (branches.data ?? []).map((b) => [b.id, b.name]) },
            { name: "price", label: "svc.price", type: "number", min: "0" },
            { name: "valid_from", label: "price.from", type: "date" },
          ]}
          onSubmit={(body) => send.mutateAsync({ path: "/branch-prices", body })} /></div>
      )}
    </Section>
  );
}

type Supplier = { id: string; name: string; phone: string | null; address: string | null; tax_id: string | null };
type Order = { id: string; status: string; created_at: string; supplier: string; total: number; items: { name: string; quantity: number; unit: string }[] };

export function Purchasing({ branchId, items }: { branchId: string; items: { id: string; name: string }[] }) {
  const { t } = useT();
  const { can } = useMe();
  const money = useMoney();
  const ask = useAsk();
  const suppliers = useGet<Supplier[]>("/suppliers");
  const orders = useGet<Order[]>(`/purchase-orders?branch_id=${branchId}`, !!branchId);
  const expiring = useGet<{ id: string; name: string; batch: string | null; expires_on: string }[]>(`/expiring?branch_id=${branchId}`, !!branchId);
  const send = useSend();
  const manage = can("inventory.manage", branchId);
  const [supplier, setSupplier] = useState("");
  const [lines, setLines] = useState([{ item_id: "", quantity: "", unit_cost: "" }]);
  const ready = lines.filter((l) => l.item_id && Number(l.quantity) > 0);
  const receive = async (order: Order) => {
    const batch = await ask.text(t("stock.batch"));
    if (batch === null) return;
    const expires = await ask.text(t("stock.expires"), "", "date");
    if (expires === null) return;
    send.mutate({ path: `/purchase-orders/${order.id}/status`, body: { status: "received", batch: batch || null, expires_on: expires || null } });
  };
  return (
    <>
      {!!expiring.data?.length && (
        <Section title={t("stock.expiring")}>
          <Table empty="" head={[t("stock.item"), t("stock.batch"), t("stock.expires")]} rows={expiring.data.map((x) => [x.name, x.batch ?? "—", <Badge tone="amber">{formatDate(x.expires_on)}</Badge>])} />
        </Section>
      )}
      <Section title={t("po.title")}>
        <ErrorNote error={orders.error ?? send.error} />
        <Table empty={t("rem.none")} head={[t("cal.date"), t("stock.supplier"), t("stock.item"), t("pay.amount"), ""]}
          rows={(orders.data ?? []).map((o) => [
            formatDate(o.created_at), o.supplier, o.items.map((i) => `${i.name} × ${Number(i.quantity)}`).join(", "), money(Number(o.total)),
            o.status === "ordered" && manage ? <div className="flex gap-1">
              <Button onClick={() => receive(o)}>{t("po.receive")}</Button>
              <Button variant="secondary" onClick={() => send.mutate({ path: `/purchase-orders/${o.id}/status`, body: { status: "cancelled" } })}>{t("common.cancel")}</Button>
            </div> : <Badge tone={o.status === "received" ? "green" : "slate"}>{t(`po.${o.status}` as Key)}</Badge>,
          ])} />
        {manage && (suppliers.data?.length ?? 0) > 0 && items.length > 0 && (
          <form className="mt-4 space-y-2 border-t border-slate-100 pt-3" onSubmit={async (e) => {
            e.preventDefault();
            try {
              await send.mutateAsync({ path: "/purchase-orders", body: { branch_id: branchId, supplier_id: supplier, items: ready.map((l) => ({ ...l, unit_cost: l.unit_cost || "0" })) } });
              setLines([{ item_id: "", quantity: "", unit_cost: "" }]);
            } catch { /* shown above */ }
          }}>
            <Select label={t("stock.supplier")} value={supplier} onChange={(e) => setSupplier(e.target.value)}>
              <option value="">—</option>
              {suppliers.data!.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
            {lines.map((line, i) => {
              const set = (patch: Partial<typeof line>) => setLines(lines.map((l, j) => (i === j ? { ...l, ...patch } : l)));
              return (
                <div key={i} className="grid grid-cols-3 gap-2">
                  <Select label={t("stock.item")} value={line.item_id} onChange={(e) => set({ item_id: e.target.value })}>
                    <option value="">—</option>
                    {items.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
                  </Select>
                  <Field label={t("plan.quantity")} type="number" min="0" step="0.001" value={line.quantity} onChange={(e) => set({ quantity: e.target.value })} />
                  <Field label={t("stock.cost")} type="number" min="0" value={line.unit_cost} onChange={(e) => set({ unit_cost: e.target.value })} />
                </div>
              );
            })}
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => setLines([...lines, { item_id: "", quantity: "", unit_cost: "" }])}>+ {t("plan.addLine")}</Button>
              <Button type="submit" disabled={!supplier || !ready.length || send.isPending}>{t("po.create")}</Button>
            </div>
          </form>
        )}
      </Section>
      <Section title={t("po.suppliers")}>
        <Table empty={t("rem.none")} head={[t("svc.name"), t("patient.phone"), t("patient.address"), t("po.taxId")]}
          rows={(suppliers.data ?? []).map((s) => [s.name, s.phone ?? "—", s.address ?? "—", s.tax_id ?? "—"])} />
        {manage && <div className="mt-3"><QuickForm busy={send.isPending}
          fields={[{ name: "name", label: "svc.name" }, { name: "phone", label: "patient.phone", optional: true }, { name: "address", label: "patient.address", optional: true }, { name: "tax_id", label: "po.taxId", optional: true }]}
          onSubmit={(body) => send.mutateAsync({ path: "/suppliers", body })} /></div>}
      </Section>
    </>
  );
}

export function Security() {
  const { t } = useT();
  const { me } = useMe();
  const send = useSend();
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const start = useMutation({
    mutationFn: async () => {
      const { api } = await import("../lib/api");
      return api<{ secret: string; uri: string }>("/auth/mfa/setup", "POST");
    },
    onSuccess: setSetup,
  });
  const enable = useMutation({
    mutationFn: async (code: string) => {
      const { api } = await import("../lib/api");
      return api<{ recovery_codes: string[] }>("/auth/mfa/enable", "POST", { code });
    },
    onSuccess: (data) => { setCodes(data.recovery_codes); setSetup(null); },
  });
  const demo = !me.user.email.includes("@");
  return (
    <>
      <PageTitle title={t("nav.security")} />
      <Section title={t("mfa.title")} actions={<Badge tone={me.user.mfa_enabled ? "green" : "slate"}>{t(me.user.mfa_enabled ? "common.active" : "common.inactive")}</Badge>}>
        <p className="mb-3 text-sm text-slate-600">{t("mfa.hint")}</p>
        {demo ? <p className="text-sm text-slate-500">{t("error.demo_account")}</p> : (
          <>
            <ErrorNote error={start.error ?? enable.error ?? send.error} />
            {codes && (
              <div role="alert" className="mb-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm">
                <p className="font-semibold">{t("mfa.recovery")}</p>
                <ul className="mt-2 grid grid-cols-2 gap-1 font-mono">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
              </div>
            )}
            {!me.user.mfa_enabled && !setup && !codes && <Button onClick={() => start.mutate()} disabled={start.isPending}>{t("mfa.enable")}</Button>}
            {setup && !me.user.mfa_enabled && (
              <div className="max-w-md space-y-3">
                <p className="text-sm">{t("mfa.key")}</p>
                <p className="break-all rounded-lg bg-slate-100 p-3 font-mono text-sm">{setup.secret}</p>
                <a className="text-sm text-brand-700 underline" href={setup.uri}>{t("mfa.open")}</a>
                <QuickForm submit={t("mfa.confirm")} busy={enable.isPending} fields={[{ name: "code", label: "mfa.code" }]} onSubmit={(v) => enable.mutateAsync(v.code!)} />
              </div>
            )}
            {me.user.mfa_enabled && (
              <QuickForm submit={t("mfa.disable")} busy={send.isPending} fields={[{ name: "password", label: "password.current", type: "password" as "text" }]}
                onSubmit={(body) => send.mutateAsync({ path: "/auth/mfa/disable", body })} />
            )}
          </>
        )}
      </Section>
    </>
  );
}
