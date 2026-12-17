import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, Ref, SelectHTMLAttributes } from "react";
import { useT } from "./lib/i18n";

const variants = {
  primary: "bg-brand-600 text-white shadow-sm hover:bg-brand-700",
  secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100",
  danger: "border border-red-300 bg-white text-red-700 hover:bg-red-50",
};

export function Button({ variant = "primary", className = "", type = "button", ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants }) {
  return <button type={type} {...props}
    className={`min-h-10 rounded-xl px-4 py-2 text-sm font-semibold transition-all active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`} />;
}

const control = "mt-1 min-h-10 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm shadow-xs transition-colors hover:border-slate-300 focus:border-brand-500 aria-invalid:border-red-500";

export function Field({ label, error, ref, ...props }:
  InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; ref?: Ref<HTMLInputElement> }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input ref={ref} {...props} className={control} aria-invalid={!!error} />
      {error && <span role="alert" className="mt-1 block text-xs text-red-700">{error}</span>}
    </label>
  );
}

export function Select({ label, children, ref, ...props }:
  SelectHTMLAttributes<HTMLSelectElement> & { label: string; ref?: Ref<HTMLSelectElement> }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <select ref={ref} {...props} className={control}>{children}</select>
    </label>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5 ${className}`}>{children}</section>;
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-bold tracking-tight text-navy-900">{title}</h1>
      <div className="flex gap-2">{children}</div>
    </header>
  );
}

export function ErrorNote({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t, errorText } = useT();
  if (!error) return null;
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      {errorText(error)}
      {onRetry && <Button variant="secondary" onClick={onRetry}>{t("common.retry")}</Button>}
    </div>
  );
}

export function Loading() {
  const { t } = useT();
  return (
    <div role="status" aria-label={t("common.loading")} className="animate-pulse space-y-3">
      {[0, 1, 2].map((i) => <div key={i} className="h-10 rounded-lg bg-slate-200" />)}
    </div>
  );
}

export function Empty({ text }: { text: string }) {
  return <p className="py-10 text-center text-sm text-slate-500">{text}</p>;
}
