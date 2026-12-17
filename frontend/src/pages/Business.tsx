/** Services, cash desk, inventory and laboratory. */
import { useState } from "react";
import { Badge, QuickForm, Ready, Section, Table, useAsk, useGet, useMoney, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useSelectedBranch } from "../lib/branch";
import { useT, type Key } from "../lib/i18n";
import { BranchPrices, Purchasing } from "./Extras";
import type { Branch } from "../lib/types";
import { Button, Empty, ErrorNote, Field, PageTitle, Select } from "../ui";

function useBranch(permission: string) {
  const { can } = useMe();
  const branches = useGet<Branch[]>("/branches");
  const { branch, setBranch } = useSelectedBranch();
  const usable = branches.data?.filter((b) => b.is_active && can(permission, b.id)) ?? [];
  return { branches, usable, branchId: usable.find((b) => b.id === branch)?.id ?? usable[0]?.id ?? "", setBranch };
}

function BranchSelect({ branch }: { branch: ReturnType<typeof useBranch> }) {
  const { t } = useT();
  if (branch.usable.length < 2) return null;
  return (
    <Select label={t("patient.branch")} value={branch.branchId} onChange={(e) => branch.setBranch(e.target.value)}>
      {branch.usable.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
    </Select>
  );
}

type Service = { id: string; name: string; category: string | null; price: number; is_active: boolean };

export function Services() {
  const { t } = useT();
  const { can, me } = useMe();
  const money = useMoney();
  const manage = can("services.manage") && me.permissions["services.manage"] === null;
  const list = useGet<Service[]>("/services");
  const send = useSend();
  const dialog = useAsk();
  const conditions = useGet<{ id: string; name: string; color: string }[]>("/dental-conditions", manage && can("medical.view"));
  const save = (s: Service, patch: Partial<Service>) => {
    const { id, ...rest } = { ...s, ...patch };
    send.mutate({ path: `/services/${id}`, method: "PUT", body: { ...rest, price: String(rest.price) } });
  };
  return (
    <>
      <PageTitle title={t("nav.services")} />
      <Ready queries={[list]}>{() => (
        <Section title={t("nav.services")}>
          <ErrorNote error={send.error} />
          <Table empty={t("svc.empty")} head={[t("svc.name"), t("svc.category"), t("svc.price"), t("common.active"), ""]}
            rows={list.data!.map((s) => [
              <span className="font-medium">{s.name}</span>, s.category ?? "—", money(s.price),
              <input type="checkbox" aria-label={`${s.name}: ${t("common.active")}`} checked={s.is_active} disabled={!manage} onChange={() => save(s, { is_active: !s.is_active })} />,
              manage && <Button variant="secondary" onClick={async () => {
                const price = await dialog.text(`${s.name}: ${t("svc.price")}`, String(s.price));
                if (price) save(s, { price: price.replace(/\s/g, "") as unknown as number });
              }}>{t("common.edit")}</Button>,
            ])} />
        </Section>
      )}</Ready>
      {manage && (
        <Section title={t("svc.new")}>
          <QuickForm busy={send.isPending} error={send.error}
            fields={[{ name: "name", label: "svc.name" }, { name: "category", label: "svc.category", optional: true }, { name: "price", label: "svc.price", type: "number", min: "0" }]}
            onSubmit={(body) => send.mutateAsync({ path: "/services", body })} />
        </Section>
      )}
      <Ready queries={[list]}>{() => <BranchPrices services={list.data!} />}</Ready>
      {manage && conditions.data && (
        <Section title={t("svc.conditions")}>
          <p className="mb-2 text-sm text-slate-600">{t("svc.conditionsHint")}</p>
          <div className="mb-3 flex flex-wrap gap-2">
            {conditions.data.map((c) => <span key={c.id} className="flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1 text-sm"><span className="h-3 w-3 rounded-full" style={{ backgroundColor: c.color }} />{c.name}</span>)}
          </div>
          <QuickForm busy={send.isPending} fields={[{ name: "name", label: "svc.name" }, { name: "color", label: "svc.color", type: "color", initial: "#2563eb" }]}
            onSubmit={(body) => send.mutateAsync({ path: "/dental-conditions", body })} />
        </Section>
      )}
    </>
  );
}

type Shift = { id: string; opened_at: string; closed_at: string | null; opened_by_name: string; opening_amount: number; expected_amount: number; counted_amount: number | null };
type Expense = { id: string; category: string; description: string | null; amount: number; method: string; created_at: string; reversed_at: string | null; reversal_reason: string | null };

export function Cash() {
  const { t } = useT();
  const { can } = useMe();
  const money = useMoney();
  const branch = useBranch("finance.view");
  const { branchId } = branch;
  const shifts = useGet<Shift[]>(`/cash-shifts?branch_id=${branchId}`, !!branchId);
  const expenses = useGet<Expense[]>(`/expenses?branch_id=${branchId}`, !!branchId);
  const send = useSend();
  const dialog = useAsk();
  const collect = can("finance.collect", branchId);
  return (
    <>
      <PageTitle title={t("nav.cash")}><BranchSelect branch={branch} /></PageTitle>
      <Ready queries={[shifts, expenses]}>{() => {
        const open = shifts.data!.find((s) => !s.closed_at);
        return (
          <>
            <ErrorNote error={send.error} />
            {open ? (
              <Section title={`${formatDate(open.opened_at)} · ${open.opened_by_name}`} actions={<Badge tone="green">{t("common.active")}</Badge>}>
                <p className="text-sm text-slate-500">{t("cash.expected")}</p>
                <p className="mb-3 text-3xl font-semibold tabular-nums">{money(open.expected_amount)}</p>
                {collect && <QuickForm key={open.id} submit={t("cash.close")} busy={send.isPending}
                  fields={[{ name: "counted_amount", label: "cash.counted", type: "number", min: "0" }, { name: "difference_reason", label: "cash.reason", optional: true }]}
                  onSubmit={(body) => send.mutateAsync({ path: `/cash-shifts/${open.id}/close`, body })} />}
              </Section>
            ) : (
              <Section title={t("cash.open")}>
                <p className="mb-3 text-sm text-slate-600">{t("cash.closedHint")}</p>
                {collect && <QuickForm key="open" submit={t("cash.open")} busy={send.isPending}
                  fields={[{ name: "opening_amount", label: "cash.opening", type: "number", min: "0", initial: "0" }]}
                  onSubmit={(body) => send.mutateAsync({ path: "/cash-shifts", body: { ...body, branch_id: branchId } })} />}
              </Section>
            )}
            <Section title={t("cash.expenses")}>
              {collect && <div className="mb-4"><QuickForm busy={send.isPending}
                fields={[
                  { name: "category", label: "cash.category" }, { name: "amount", label: "pay.amount", type: "number", min: "0" },
                  { name: "method", label: "pay.method", options: [["cash", t("pay.cash")], ["card", t("pay.card")], ["transfer", t("pay.transfer")]] },
                  { name: "description", label: "cash.description", optional: true },
                ]}
                onSubmit={(body) => send.mutateAsync({ path: "/expenses", body: { ...body, branch_id: branchId } })} /></div>}
              <Table empty={t("rem.none")} head={[t("cal.date"), t("cash.category"), t("pay.amount"), t("pay.method"), ""]}
                rows={expenses.data!.map((e) => [
                  formatDate(e.created_at), <span className={e.reversed_at ? "text-slate-500 line-through" : ""}>{e.category}{e.description ? ` — ${e.description}` : ""}</span>,
                  money(e.amount), t(`pay.${e.method}` as Key),
                  !e.reversed_at && can("finance.approve", branchId) && <Button variant="secondary" onClick={async () => {
                    const reason = await dialog.text(t("pay.reason"));
                    if (reason && reason.length >= 3) send.mutate({ path: `/expenses/${e.id}/reverse`, body: { reason } });
                  }}>{t("cash.reverse")}</Button>,
                ])} />
            </Section>
            <Section title={t("cash.history")}>
              <Table empty={t("rem.none")} head={[t("cal.date"), t("audit.user"), t("cash.expected"), t("cash.counted"), t("cash.difference")]}
                rows={shifts.data!.filter((s) => s.closed_at).map((s) => {
                  const diff = (s.counted_amount ?? 0) - s.expected_amount;
                  return [formatDate(s.opened_at), s.opened_by_name, money(s.expected_amount), money(s.counted_amount),
                    <Badge tone={diff === 0 ? "green" : "red"}>{money(diff)}</Badge>];
                })} />
            </Section>
          </>
        );
      }}</Ready>
    </>
  );
}

type Stock = { id: string; name: string; unit: string; min_quantity: number; quantity: number; low: boolean; earliest_expiry: string | null };
type Movement = { id: string; item_name: string; unit: string; kind: string; quantity: number; reason: string | null; supplier: string | null; author: string; created_at: string };

export function Inventory() {
  const { t } = useT();
  const { can, me } = useMe();
  const branch = useBranch("inventory.view");
  const { branchId } = branch;
  const stock = useGet<Stock[]>(`/stock?branch_id=${branchId}`, !!branchId);
  const moves = useGet<Movement[]>(`/stock-movements?branch_id=${branchId}`, !!branchId);
  const send = useSend();
  const manage = can("inventory.manage", branchId);
  const consumeOnly = !manage && can("inventory.consume", branchId);
  return (
    <>
      <PageTitle title={t("nav.inventory")}><BranchSelect branch={branch} /></PageTitle>
      <Ready queries={[stock, moves]}>{() => (
        <>
          <Section title={t("stock.quantity")}>
            <Table empty={t("stock.empty")} head={[t("stock.item"), t("stock.quantity"), t("stock.min"), t("stock.expiry"), ""]}
              rows={stock.data!.map((s) => [
                <span className="font-medium">{s.name}</span>, `${s.quantity} ${s.unit}`, `${s.min_quantity} ${s.unit}`,
                formatDate(s.earliest_expiry), s.low && <Badge tone="red">{t("stock.low")}</Badge>,
              ])} />
          </Section>
          {manage && stock.data!.length > 0 && (
            <Section title={t("stock.move")}>
              <QuickForm busy={send.isPending} error={send.error}
                fields={[
                  { name: "item_id", label: "stock.item", options: stock.data!.map((s) => [s.id, `${s.name} (${s.quantity} ${s.unit})`]) },
                  { name: "kind", label: "stock.kind", options: (["purchase", "consume", "return", "writeoff", "adjust"] as const).map((k) => [k, t(`stock.${k}`)]) },
                  { name: "quantity", label: "plan.quantity", type: "number", step: "0.001" },
                  { name: "unit_cost", label: "stock.cost", type: "number", min: "0", optional: true },
                  { name: "supplier", label: "stock.supplier", optional: true },
                  { name: "batch", label: "stock.batch", optional: true },
                  { name: "expires_on", label: "stock.expires", type: "date", optional: true },
                  { name: "reason", label: "pay.reason", optional: true },
                ]}
                onSubmit={(body) => send.mutateAsync({ path: "/stock-movements", body: { ...body, branch_id: branchId } })} />
            </Section>
          )}
          {consumeOnly && stock.data!.length > 0 && (
            <Section title={t("stock.consume")}>
              <QuickForm busy={send.isPending} error={send.error}
                fields={[
                  { name: "item_id", label: "stock.item", options: stock.data!.map((s) => [s.id, `${s.name} (${s.quantity} ${s.unit})`]) },
                  { name: "quantity", label: "plan.quantity", type: "number", step: "0.001", min: "0" },
                  { name: "reason", label: "pay.reason", optional: true },
                ]}
                onSubmit={(body) => send.mutateAsync({ path: "/stock-movements", body: { ...body, kind: "consume", branch_id: branchId } })} />
            </Section>
          )}
          {manage && me.permissions["inventory.manage"] === null && (
            <Section title={t("stock.newItem")}>
              <QuickForm busy={send.isPending} error={send.error}
                fields={[{ name: "name", label: "svc.name" }, { name: "unit", label: "stock.unit", initial: "dona" }, { name: "min_quantity", label: "stock.min", type: "number", min: "0", initial: "0" }]}
                onSubmit={(body) => send.mutateAsync({ path: "/inventory-items", body })} />
            </Section>
          )}
          <Purchasing branchId={branchId} items={stock.data!} />
          <Section title={t("stock.moves")}>
            <Table empty={t("rem.none")} head={[t("cal.date"), t("stock.item"), t("stock.kind"), t("plan.quantity"), t("pay.reason"), t("audit.user")]}
              rows={moves.data!.map((m) => [formatDate(m.created_at), m.item_name, t(`stock.${m.kind}` as Key), `${m.quantity > 0 ? "+" : ""}${m.quantity} ${m.unit}`, m.reason ?? m.supplier ?? "—", m.author])} />
          </Section>
        </>
      )}</Ready>
    </>
  );
}

type LabOrder = { id: string; patient_id: string; patient_name: string; partner: string; description: string; tooth: number | null; cost: number; due_date: string; status: string; late: boolean; next_statuses: string[] };

export function Lab() {
  const { t } = useT();
  const { can } = useMe();
  const money = useMoney();
  const list = useGet<LabOrder[]>("/lab-orders");
  const send = useSend();
  const [search, setSearch] = useState("");
  const found = useGet<{ id: string; branch_id: string; card_number: number; name: string }[]>(
    `/lab-orders/patients?${new URLSearchParams({ q: search })}`, can("lab.manage") && search.trim().length >= 2);
  const manage = can("lab.manage");
  return (
    <>
      <PageTitle title={t("nav.lab")} />
      <Ready queries={[list]}>{() => (
        <Section title={t("nav.lab")}>
          <ErrorNote error={send.error} />
          {list.data!.length === 0 ? <Empty text={t("lab.empty")} /> : (
            <Table empty="" head={[t("cal.patient"), t("lab.description"), t("lab.partner"), t("lab.cost"), t("lab.due"), "", ""]}
              rows={list.data!.map((o) => [
                o.patient_name, `${o.description}${o.tooth ? ` (${o.tooth})` : ""}`, o.partner, money(o.cost),
                <>{formatDate(o.due_date)} {o.late && <Badge tone="red">{t("lab.late")}</Badge>}</>,
                <Badge tone={o.status === "delivered" ? "green" : "blue"}>{t(`lab.${o.status}` as Key)}</Badge>,
                <div className="flex flex-wrap gap-1">{manage && o.next_statuses.map((s) => (
                  <Button key={s} variant="secondary" disabled={send.isPending} onClick={() => send.mutate({ path: `/lab-orders/${o.id}/status`, body: { status: s } })}>→ {t(`lab.${s}` as Key)}</Button>
                ))}</div>,
              ])} />
          )}
        </Section>
      )}</Ready>
      {manage && (
        <Section title={t("lab.new")}>
          <div className="mb-3"><Field label={t("cal.findPatient")} value={search} onChange={(e) => setSearch(e.target.value)} /></div>
          {!!found.data?.length && (
            <QuickForm key={search} busy={send.isPending} error={send.error}
              fields={[
                { name: "patient", label: "cal.patient", options: found.data.map((p) => [`${p.id}|${p.branch_id}`, `${p.name} · №${p.card_number}`]) },
                { name: "partner", label: "lab.partner" }, { name: "description", label: "lab.description" },
                { name: "tooth", label: "plan.toothOptional", type: "number", optional: true },
                { name: "cost", label: "lab.cost", type: "number", min: "0", initial: "0" },
                { name: "due_date", label: "lab.due", type: "date" },
              ]}
              onSubmit={({ patient, ...body }) => {
                const [patient_id, branch_id] = patient!.split("|");
                return send.mutateAsync({ path: "/lab-orders", body: { ...body, patient_id, branch_id } });
              }} />
          )}
        </Section>
      )}
    </>
  );
}
