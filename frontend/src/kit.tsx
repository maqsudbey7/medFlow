/** Data hooks and compact building blocks shared by the business pages. */
import { useMutation, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useForm } from "react-hook-form";
import { api } from "./lib/api";
import { ask } from "./lib/ask";
import { useT, type Key } from "./lib/i18n";
import { Button, Card, Empty, ErrorNote, Field, Loading, Select } from "./ui";

export const useGet = <T,>(path: string, enabled = true) =>
  useQuery({ queryKey: [path], queryFn: () => api<T>(path), enabled });

export const useSend = () =>
  useMutation({ mutationFn: ({ path, body, method = "POST" }: { path: string; body?: unknown; method?: string }) => api(path, method, body) });

export function useMoney() {
  const { t } = useT();
  return (value: number | null | undefined) =>
    value == null ? "—" : `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(value)} ${t("money.currency")}`;
}

export type FieldSpec = {
  name: string; label: Key; type?: "text" | "number" | "date" | "color"; optional?: boolean;
  options?: [value: string, label: string][]; initial?: string; step?: string; min?: string;
};

/** A short form described by data. Empty optional fields are sent as null. */
export function QuickForm({ fields, onSubmit, submit, error, busy }: {
  fields: FieldSpec[]; onSubmit: (values: Record<string, string | null>) => Promise<unknown>;
  submit?: string; error?: unknown; busy?: boolean;
}) {
  const { t } = useT();
  const form = useForm<Record<string, string>>({
    defaultValues: Object.fromEntries(fields.map((f) => [f.name, f.initial ?? ""])),
  });
  const send = form.handleSubmit(async (values) => {
    const body = Object.fromEntries(fields.map((f) => [f.name, values[f.name]?.trim() || (f.optional ? null : "")]));
    try { await onSubmit(body); form.reset(); } catch { /* shown through `error` */ }
  });
  return (
    <form className="grid gap-3 sm:grid-cols-3" noValidate onSubmit={send}>
      {fields.map((f) => {
        const rules = { validate: (v: string) => f.optional || !!v?.trim() || t("common.required") };
        const message = form.formState.errors[f.name]?.message as string | undefined;
        return f.options ? (
          <div key={f.name}>
            <Select label={t(f.label)} aria-invalid={!!message} {...form.register(f.name, rules)}>
              <option value="">—</option>
              {f.options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
            {message && <span role="alert" className="text-xs text-red-700">{message}</span>}
          </div>
        ) : (
          <Field key={f.name} label={t(f.label)} type={f.type ?? "text"} step={f.step} min={f.min} error={message} {...form.register(f.name, rules)} />
        );
      })}
      <div className="self-end"><Button type="submit" disabled={busy}>{submit ?? t("common.add")}</Button></div>
      {!!error && <div className="sm:col-span-3"><ErrorNote error={error} /></div>}
    </form>
  );
}

export function Section({ title, children, actions }: { title: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <Card className="mb-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold text-navy-900">{title}</h2>
        {actions}
      </div>
      {children}
    </Card>
  );
}

export function Table({ head, rows, empty }: { head: string[]; rows: ReactNode[][]; empty: string }) {
  if (rows.length === 0) return <Empty text={empty} />;
  return (
    <div className="overflow-x-auto">
      <table className="stack w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
          <tr>{head.map((h, i) => <th key={i} className="py-2 pr-3 font-medium">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((cells, i) => (
            <tr key={i} className="border-b border-slate-100">{cells.map((c, j) => <td key={j} data-label={head[j]} className="py-2 pr-3">{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Loading and error states for one or more queries. */
export function Ready({ queries, children }: { queries: { isPending: boolean; error: unknown }[]; children: () => ReactNode }) {
  const failed = queries.find((q) => q.error);
  if (failed) return <ErrorNote error={failed.error} />;
  if (queries.some((q) => q.isPending)) return <Loading />;
  return <>{children()}</>;
}

export function Badge({ children, tone = "slate" }: { children: ReactNode; tone?: "slate" | "green" | "red" | "amber" | "blue" }) {
  const tones = { slate: "bg-slate-100 text-slate-700", green: "bg-green-100 text-green-800", red: "bg-red-100 text-red-800", amber: "bg-amber-100 text-amber-800", blue: "bg-brand-50 text-brand-700" };
  return <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}

export function useAsk() {
  const { t } = useT();
  const labels = { ok: t("common.ok"), cancel: t("common.cancel") };
  return {
    text: async (title: string, initial = "", type = "text") => (await ask(title, { ...labels, initial, type }))?.trim() ?? null,
    confirm: async (title: string) => (await ask(title, { ...labels, input: false })) !== null,
  };
}
