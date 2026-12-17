/** Treatment plans and account of one patient. */
import { useState } from "react";
import { Badge, QuickForm, Ready, Section, Table, useAsk, useGet, useMoney, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import { printDocument } from "../lib/print";
import type { Patient } from "../lib/types";
import { Button, Empty, ErrorNote, Field, Select } from "../ui";

type Service = { id: string; name: string; price: number; is_active: boolean };
type Line = { service_id: string; quantity: number; discount: number; tooth: string; surfaces: string; doctor_id: string; duration: string };
const emptyLine: Line = { service_id: "", quantity: 1, discount: 0, tooth: "", surfaces: "", doctor_id: "", duration: "" };
const toBody = (lines: Line[]) => lines.filter((l) => l.service_id).map((l) => ({
  service_id: l.service_id, quantity: l.quantity || 1, discount: String(l.discount || 0), tooth: l.tooth ? Number(l.tooth) : null,
  surfaces: [..."MODVL"].filter((s) => l.surfaces.toUpperCase().includes(s)).join(""),
  doctor_id: l.doctor_id || null, duration_min: l.duration ? Number(l.duration) : null,
}));

function Lines({ lines, set, services, discount, teeth }: {
  lines: Line[]; set: (l: Line[]) => void; services: Service[]; discount: boolean; teeth: boolean;
}) {
  const { t } = useT();
  const money = useMoney();
  const { can } = useMe();
  const doctors = useGet<{ user_id: string; full_name: string }[]>("/doctors", teeth && can("appointments.view"));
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
          {teeth && <div className="w-40"><Field label={t("plan.surfaces")} maxLength={5} value={line.surfaces} onChange={(e) => patch(i, { surfaces: e.target.value })} /></div>}
          {teeth && <div className="w-44"><Select label={t("plan.doctor")} value={line.doctor_id} onChange={(e) => patch(i, { doctor_id: e.target.value })}>
            <option value="">—</option>{doctors.data?.map((d) => <option key={d.user_id} value={d.user_id}>{d.full_name}</option>)}
          </Select></div>}
          {teeth && <div className="w-32"><Field label={t("plan.duration")} type="number" min={5} max={480} step={5} value={line.duration} onChange={(e) => patch(i, { duration: e.target.value })} /></div>}
          <div className="w-20"><Field label={t("plan.quantity")} type="number" min={1} max={100} value={line.quantity || ""} onChange={(e) => patch(i, { quantity: Number(e.target.value) })} /></div>
          {discount && <div className="w-32"><Field label={t("plan.discount")} type="number" min={0} value={line.discount || ""} onChange={(e) => patch(i, { discount: Number(e.target.value) })} /></div>}
        </div>
      ))}
      <Button variant="secondary" onClick={() => set([...lines, emptyLine])}>+ {t("plan.addLine")}</Button>
    </div>
  );
}

type PlanItem = { surfaces: string; id: string; name: string; tooth: number | null; quantity: number; amount: number; status: string; next_statuses: string[] };
type Plan = { progress: string; id: string; title: string; status: string; approval_note: string | null; total: number; created_at: string; items: PlanItem[] };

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
              <Badge tone={plan.progress === "completed" ? "green" : plan.status === "cancelled" ? "slate" : plan.status === "approved" ? "blue" : "amber"}>{t(`progress.${plan.progress}` as Key)}</Badge>
              <Button variant="secondary" onClick={() => printDocument(plan.title,
                [`${patient.last_name} ${patient.first_name} · №${patient.card_number}`, formatDate(plan.created_at)],
                [t("plan.service"), t("teeth.tooth"), t("plan.quantity"), t("pay.amount")],
                plan.items.filter((i) => i.status !== "cancelled").map((i) => [i.name, i.tooth ? `${i.tooth} ${i.surfaces}` : "—", String(i.quantity), money(Number(i.amount))]),
                [[t("plan.total"), money(Number(plan.total))]], "")}>{t("plan.print")}</Button>
              {editable && plan.status === "proposed" && <Button onClick={() => decide(plan, "approved")}>{t("plan.approve")}</Button>}
              {editable && plan.status !== "cancelled" && !plan.items.some((i) => ["in_progress", "completed"].includes(i.status))
                && <Button variant="secondary" onClick={() => decide(plan, "cancelled")}>{t("item.drop")}</Button>}
            </div>}>
            <Table empty="" head={[t("plan.service"), t("teeth.tooth"), t("plan.quantity"), t("pay.amount"), "", ""]}
              rows={plan.items.map((i) => [
                i.name, i.tooth ? `${i.tooth} ${i.surfaces}` : "—", i.quantity, money(i.amount),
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

type Invoice = { id: string; number: number; total: number; paid: number; due: number; voided_at: string | null; created_at: string; items: { name: string; quantity: number; amount: number }[] };
type Payment = { id: string; amount: number; method: string; unused: number; created_at: string; refunds: { amount: number; reason: string }[]; refundable: { invoice_id: string | null; amount: number }[] };
type Account = { invoices: Invoice[]; payments: Payment[]; debt: number; advance: number };
type Billable = { id: string; name: string; tooth: number | null; amount: number };

export function Money({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can, me } = useMe();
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
                <div className="flex flex-wrap gap-1">
                  {!i.voided_at && <Button variant="secondary" onClick={() => printDocument(`${t("inv.receipt")} №${i.number}`,
                    [me.clinic.name, `${patient.last_name} ${patient.first_name} · №${patient.card_number}`, formatDate(i.created_at)],
                    [t("plan.service"), t("plan.quantity"), t("pay.amount")], i.items.map((x) => [x.name, String(x.quantity), money(Number(x.amount))]),
                    [[t("plan.total"), money(Number(i.total))], [t("inv.paid"), money(Number(i.paid))], [t("inv.due"), money(Number(i.due))]], t("inv.notFiscal"))}>{t("inv.print")}</Button>}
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
