/** Dental chart, treatment plans and account of one patient. */
import { useState } from "react";
import { Badge, QuickForm, Ready, Section, Table, useAsk, useGet, useMoney, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Patient } from "../lib/types";
import { Button, Empty, ErrorNote, Field, Select } from "../ui";

type Service = { id: string; name: string; price: number; is_active: boolean };
type ToothRecord = {
  id: string; tooth: number; surfaces: string; condition: string; color: string; note: string | null;
  author: string; created_at: string; retracted_at: string | null; retraction_reason: string | null;
};

// FDI numbering, as seen by the dentist facing the patient.
const UPPER = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28];
const LOWER = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38];
const MILK_UPPER = [55, 54, 53, 52, 51, 61, 62, 63, 64, 65];
const MILK_LOWER = [85, 84, 83, 82, 81, 71, 72, 73, 74, 75];

export function Teeth({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const editable = can("medical.edit", patient.branch_id);
  const records = useGet<ToothRecord[]>(`/patients/${patient.id}/teeth`);
  const conditions = useGet<{ id: string; name: string; color: string }[]>("/dental-conditions");
  const send = useSend();
  const dialog = useAsk();
  const [tooth, setTooth] = useState<number | null>(null);
  const [milk, setMilk] = useState(false);
  return (
    <Ready queries={[records, conditions]}>{() => {
      const current = records.data!.filter((r) => !r.retracted_at);
      const row = (numbers: number[]) => (
        <div className="flex justify-center gap-1">
          {numbers.map((n) => {
            const found = current.filter((r) => r.tooth === n);
            return (
              <button key={n} onClick={() => setTooth(n === tooth ? null : n)} aria-pressed={n === tooth}
                aria-label={`${t("teeth.tooth")} ${n}: ${found.map((r) => r.condition).join(", ")}`}
                title={found.map((r) => `${r.condition} ${r.surfaces}`).join(", ")}
                className={`flex h-14 w-9 shrink-0 flex-col items-center justify-between rounded-lg border-2 py-1 text-xs tabular-nums hover:bg-brand-50 ${n === tooth ? "border-brand-600 bg-brand-50" : "border-slate-200 bg-white"}`}>
                <span className="font-semibold">{n}</span>
                <span className="flex flex-wrap justify-center gap-0.5">
                  {found.slice(0, 4).map((r) => <span key={r.id} className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: r.color }} />)}
                </span>
              </button>
            );
          })}
        </div>
      );
      const shown = records.data!.filter((r) => !tooth || r.tooth === tooth).slice().reverse();
      return (
        <>
          <Section title={t("tab.teeth")} actions={
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={milk} onChange={(e) => setMilk(e.target.checked)} />{t("teeth.milk")}</label>}>
            <p className="mb-3 text-sm text-slate-600">{t("teeth.hint")}</p>
            <div className="space-y-2 overflow-x-auto pb-2">
              <div className="min-w-max space-y-2">{row(UPPER)}{milk && row(MILK_UPPER)}{milk && row(MILK_LOWER)}{row(LOWER)}</div>
            </div>
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
              {conditions.data!.map((c) => <span key={c.id} className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: c.color }} />{c.name}</span>)}
            </div>
          </Section>
          {tooth && editable && (
            <Section title={`${t("teeth.tooth")} ${tooth}`}>
              <QuickForm key={tooth} busy={send.isPending} error={send.error}
                fields={[
                  { name: "condition_id", label: "teeth.condition", options: conditions.data!.map((c) => [c.id, c.name]) },
                  { name: "surfaces", label: "teeth.surfaces", optional: true },
                  { name: "note", label: "cal.note", optional: true },
                ]}
                onSubmit={(v) => send.mutateAsync({
                  path: `/patients/${patient.id}/teeth`,
                  // accept any order and case, send in the fixed M O D V L order
                  body: { ...v, tooth, surfaces: [..."MODVL"].filter((s) => v.surfaces?.toUpperCase().includes(s)).join("") },
                })} />
            </Section>
          )}
          <Section title={t("teeth.history")}>
            <Table empty={t("teeth.empty")} head={[t("cal.date"), t("teeth.tooth"), t("teeth.condition"), t("cal.note"), t("cal.doctor"), ""]}
              rows={shown.map((r) => [
                formatDate(r.created_at), r.tooth,
                <span className={r.retracted_at ? "text-slate-500 line-through" : ""}>{r.condition} {r.surfaces}</span>,
                r.retracted_at ? `${t("allergy.retracted")}: ${r.retraction_reason}` : r.note,
                r.author,
                editable && !r.retracted_at && <Button variant="secondary" onClick={async () => {
                  const reason = await dialog.text(t("allergy.reason"));
                  if (reason && reason.length >= 3) send.mutate({ path: `/teeth/${r.id}/retract`, body: { reason } });
                }}>{t("allergy.retract")}</Button>,
              ])} />
          </Section>
        </>
      );
    }}</Ready>
  );
}

type Line = { service_id: string; quantity: number; discount: number; tooth: string };
const emptyLine: Line = { service_id: "", quantity: 1, discount: 0, tooth: "" };
const toBody = (lines: Line[]) => lines.filter((l) => l.service_id).map((l) => ({
  service_id: l.service_id, quantity: l.quantity || 1, discount: String(l.discount || 0), tooth: l.tooth ? Number(l.tooth) : null,
}));

function Lines({ lines, set, services, discount, teeth }: {
  lines: Line[]; set: (l: Line[]) => void; services: Service[]; discount: boolean; teeth: boolean;
}) {
  const { t } = useT();
  const money = useMoney();
  const patch = (i: number, value: Partial<Line>) => set(lines.map((l, j) => (i === j ? { ...l, ...value } : l)));
  return (
    <div className="space-y-2">
      {lines.map((line, i) => (
        <div key={i} className="flex flex-wrap items-end gap-2">
          <div className="min-w-56 flex-1">
            <Select label={t("plan.service")} value={line.service_id} onChange={(e) => patch(i, { service_id: e.target.value })}>
              <option value="">—</option>
              {services.filter((s) => s.is_active).map((s) => <option key={s.id} value={s.id}>{s.name} — {money(s.price)}</option>)}
            </Select>
          </div>
          {teeth && <div className="w-32"><Field label={t("plan.toothOptional")} type="number" min={11} max={85} value={line.tooth} onChange={(e) => patch(i, { tooth: e.target.value })} /></div>}
          <div className="w-20"><Field label={t("plan.quantity")} type="number" min={1} max={100} value={line.quantity || ""} onChange={(e) => patch(i, { quantity: Number(e.target.value) })} /></div>
          {discount && <div className="w-32"><Field label={t("plan.discount")} type="number" min={0} value={line.discount || ""} onChange={(e) => patch(i, { discount: Number(e.target.value) })} /></div>}
        </div>
      ))}
      <Button variant="secondary" onClick={() => set([...lines, emptyLine])}>+ {t("plan.addLine")}</Button>
    </div>
  );
}

type PlanItem = { id: string; name: string; tooth: number | null; quantity: number; amount: number; status: string; next_statuses: string[] };
type Plan = { id: string; title: string; status: string; approval_note: string | null; total: number; created_at: string; items: PlanItem[] };

const ITEM_ACTION: Record<string, Key> = { in_progress: "item.start", completed: "item.finish", cancelled: "item.drop" };

export function Plans({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const money = useMoney();
  const editable = can("medical.edit", patient.branch_id);
  const plans = useGet<Plan[]>(`/patients/${patient.id}/plans`);
  const services = useGet<Service[]>("/services", editable);
  const send = useSend();
  const dialog = useAsk();
  const [title, setTitle] = useState("");
  const [lines, setLines] = useState<Line[]>([emptyLine]);
  const decide = async (plan: Plan, status: "approved" | "cancelled") => {
    const note = await dialog.text(t(status === "approved" ? "plan.approvalNote" : "pay.reason"));
    if (note && note.length >= 3) send.mutate({ path: `/plans/${plan.id}/decision`, body: { status, note } });
  };
  return (
    <Ready queries={[plans]}>{() => (
      <>
        <ErrorNote error={send.error} />
        {plans.data!.length === 0 && <Empty text={t("plan.empty")} />}
        {plans.data!.map((plan) => (
          <Section key={plan.id} title={`${plan.title} · ${formatDate(plan.created_at)}`} actions={
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={plan.status === "approved" ? "green" : plan.status === "cancelled" ? "slate" : "amber"}>{t(`plan.${plan.status}` as Key)}</Badge>
              {editable && plan.status === "proposed" && <Button onClick={() => decide(plan, "approved")}>{t("plan.approve")}</Button>}
              {editable && plan.status !== "cancelled" && !plan.items.some((i) => ["in_progress", "completed"].includes(i.status))
                && <Button variant="secondary" onClick={() => decide(plan, "cancelled")}>{t("item.drop")}</Button>}
            </div>}>
            <Table empty="" head={[t("plan.service"), t("teeth.tooth"), t("plan.quantity"), t("pay.amount"), "", ""]}
              rows={plan.items.map((i) => [
                i.name, i.tooth ?? "—", i.quantity, money(i.amount),
                <Badge tone={i.status === "completed" ? "green" : i.status === "in_progress" ? "blue" : "slate"}>{t(`item.${i.status}` as Key)}</Badge>,
                <div className="flex gap-1">{editable && i.next_statuses.map((s) => (
                  <Button key={s} variant="secondary" disabled={send.isPending} onClick={() => send.mutate({ path: `/treatment-items/${i.id}/status`, body: { status: s } })}>{t(ITEM_ACTION[s])}</Button>
                ))}</div>,
              ])} />
            <p className="mt-2 text-right text-sm font-semibold">{t("plan.total")}: {money(plan.total)}</p>
          </Section>
        ))}
        {editable && (
          <Section title={t("plan.new")}>
            <form className="space-y-3" onSubmit={async (e) => {
              e.preventDefault();
              try {
                await send.mutateAsync({ path: `/patients/${patient.id}/plans`, body: { title, items: toBody(lines) } });
                setTitle(""); setLines([emptyLine]);
              } catch { /* shown above */ }
            }}>
              <Field label={t("plan.title")} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
              <Lines lines={lines} set={setLines} services={services.data ?? []} teeth discount={can("finance.approve", patient.branch_id)} />
              <Button type="submit" disabled={send.isPending || !title.trim() || toBody(lines).length === 0}>{t("common.save")}</Button>
              <ErrorNote error={send.error} />
            </form>
          </Section>
        )}
      </>
    )}</Ready>
  );
}

type Invoice = { id: string; number: number; total: number; paid: number; due: number; voided_at: string | null; created_at: string; items: { name: string; quantity: number }[] };
type Payment = { id: string; amount: number; method: string; unused: number; created_at: string; refunds: { amount: number; reason: string }[]; refundable: { invoice_id: string | null; amount: number }[] };
type Account = { invoices: Invoice[]; payments: Payment[]; debt: number; advance: number };
type Billable = { id: string; name: string; tooth: number | null; amount: number };

export function Money({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const money = useMoney();
  const collect = can("finance.collect", patient.branch_id);
  const approve = can("finance.approve", patient.branch_id);
  const account = useGet<Account>(`/patients/${patient.id}/account`);
  const billable = useGet<Billable[]>(`/patients/${patient.id}/billable`, collect);
  const services = useGet<Service[]>("/services", collect);
  const send = useSend();
  const dialog = useAsk();
  const [picked, setPicked] = useState<string[]>([]);
  const [lines, setLines] = useState<Line[]>([emptyLine]);
  // One key per intended payment: a retry reuses it, the next payment gets a new one.
  const [paymentKey, setPaymentKey] = useState(() => crypto.randomUUID());

  const refund = async (payment: Payment, source: Payment["refundable"][number]) => {
    const amount = await dialog.text(t("pay.refundAmount"), String(source.amount));
    if (!amount) return;
    const reason = await dialog.text(t("pay.reason"));
    if (reason && reason.length >= 3) send.mutate({ path: "/refunds", body: { payment_id: payment.id, invoice_id: source.invoice_id, amount, reason } });
  };
  return (
    <Ready queries={[account]}>{() => {
      const { invoices, payments, debt, advance } = account.data!;
      const open = invoices.filter((i) => !i.voided_at && i.due > 0);
      const source = payments.find((p) => p.unused > 0);
      const invoiceBody = { patient_id: patient.id, branch_id: patient.branch_id, treatment_item_ids: picked, lines: toBody(lines).map(({ tooth: _, ...l }) => l) };
      return (
        <>
          <div className="mb-5 grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-sm text-slate-500">{t("pay.debt")}</p><p className={`text-2xl font-semibold tabular-nums ${debt > 0 ? "text-red-700" : ""}`}>{money(debt)}</p></div>
            <div className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-sm text-slate-500">{t("pay.advance")}</p><p className="text-2xl font-semibold tabular-nums">{money(advance)}</p></div>
          </div>
          <ErrorNote error={send.error} />
          {collect && (
            <Section title={t("pay.take")}>
              <QuickForm key={paymentKey} submit={t("pay.take")} busy={send.isPending}
                fields={[
                  { name: "invoice_id", label: "inv.number", optional: true, options: open.map((i) => [i.id, `№${i.number} — ${money(i.due)}`]), initial: open[0]?.id },
                  { name: "amount", label: "pay.amount", type: "number", min: "0", initial: open[0] ? String(open[0].due) : "" },
                  { name: "method", label: "pay.method", options: [["cash", t("pay.cash")], ["card", t("pay.card")], ["transfer", t("pay.transfer")]] },
                ]}
                onSubmit={async (v) => {
                  await send.mutateAsync({ path: "/payments", body: { ...v, patient_id: patient.id, branch_id: patient.branch_id, idempotency_key: paymentKey } });
                  setPaymentKey(crypto.randomUUID());
                }} />
            </Section>
          )}
          <Section title={t("tab.money")}>
            <Table empty={t("inv.empty")} head={[t("inv.number"), t("cal.date"), t("plan.service"), t("pay.amount"), t("inv.paid"), t("inv.due"), ""]}
              rows={invoices.map((i) => [
                i.number, formatDate(i.created_at), i.items.map((x) => `${x.name}${x.quantity > 1 ? ` ×${x.quantity}` : ""}`).join(", "),
                money(i.total), money(i.paid), i.voided_at ? <Badge>{t("inv.voided")}</Badge> : <span className={i.due > 0 ? "font-semibold text-red-700" : ""}>{money(i.due)}</span>,
                <div className="flex gap-1">
                  {collect && !i.voided_at && i.due > 0 && source && <Button variant="secondary" onClick={() => send.mutate({ path: `/payments/${source.id}/allocate`, body: { invoice_id: i.id } })}>{t("pay.useAdvance")}</Button>}
                  {approve && !i.voided_at && i.paid === 0 && <Button variant="secondary" onClick={async () => {
                    const reason = await dialog.text(t("pay.reason"));
                    if (reason && reason.length >= 3) send.mutate({ path: `/invoices/${i.id}/void`, body: { reason } });
                  }}>{t("inv.void")}</Button>}
                </div>,
              ])} />
          </Section>
          <Section title={t("pay.history")}>
            <Table empty={t("rem.none")} head={[t("cal.date"), t("pay.amount"), t("pay.method"), t("pay.refunded"), ""]}
              rows={payments.map((p) => [
                formatDate(p.created_at), money(p.amount), t(`pay.${p.method}` as Key),
                p.refunds.map((r) => `${money(r.amount)} (${r.reason})`).join(", ") || "—",
                <div className="flex flex-wrap gap-1">{approve && p.refundable.map((s) => (
                  <Button key={s.invoice_id ?? "advance"} variant="secondary" onClick={() => refund(p, s)}>
                    {t("pay.refund")}: {s.invoice_id ? `№${invoices.find((i) => i.id === s.invoice_id)?.number}` : t("pay.asAdvance")}
                  </Button>
                ))}</div>,
              ])} />
          </Section>
          {collect && (
            <Section title={t("inv.new")}>
              <form className="space-y-3" onSubmit={async (e) => {
                e.preventDefault();
                try { await send.mutateAsync({ path: "/invoices", body: invoiceBody }); setPicked([]); setLines([emptyLine]); } catch { /* shown below */ }
              }}>
                {!!billable.data?.length && (
                  <fieldset className="space-y-1">
                    <legend className="mb-1 text-sm font-medium">{t("inv.completedWork")}</legend>
                    {billable.data.map((b) => (
                      <label key={b.id} className="flex items-center gap-2 text-sm">
                        <input type="checkbox" checked={picked.includes(b.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, b.id] : picked.filter((x) => x !== b.id))} />
                        {b.name}{b.tooth ? ` (${b.tooth})` : ""} — {money(b.amount)}
                      </label>
                    ))}
                  </fieldset>
                )}
                <p className="text-sm font-medium">{t("inv.otherServices")}</p>
                <Lines lines={lines} set={setLines} services={services.data ?? []} teeth={false} discount={approve} />
                <Button type="submit" disabled={send.isPending || (!picked.length && !invoiceBody.lines.length)}>{t("inv.new")}</Button>
                <ErrorNote error={send.error} />
              </form>
            </Section>
          )}
        </>
      );
    }}</Ready>
  );
}
