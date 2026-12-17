import { useMutation, useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { api } from "../lib/api";
import { useT } from "../lib/i18n";
import { LangSwitch, Logo } from "../Shell";
import { Button, Card, ErrorNote, Field } from "../ui";

type Account = { login: string; name: string };

export function Login({ onDone }: { onDone: () => void }) {
  const { t } = useT();
  const form = useForm<{ email: string; password: string; code?: string }>({ defaultValues: { email: "", password: "", code: "" } });
  const login = useMutation({
    mutationFn: (values: { email: string; password: string; code?: string }) => api("/auth/login", "POST", { ...values, code: values.code?.trim() || null }),
    onSuccess: onDone,
  });
  const demo = useQuery({ queryKey: ["demo"], queryFn: () => api<{ accounts: Account[] }>("/auth/demo") });
  const { errors } = form.formState;
  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-to-br from-navy-900 via-navy-800 to-brand-700 p-4">
      <Card className="w-full max-w-md !p-6 shadow-2xl sm:!p-8">
        <div className="mb-6 flex items-center justify-between text-navy-900"><Logo /><LangSwitch /></div>
        <h1 className="mb-4 text-xl font-bold text-navy-900">{t("login.title")}</h1>
        <form className="space-y-4" noValidate onSubmit={form.handleSubmit((v) => login.mutate(v))}>
          <Field label={t("login.name")} autoComplete="username" autoCapitalize="none" autoCorrect="off"
            error={errors.email && t("common.required")} {...form.register("email", { required: true })} />
          <Field label={t("login.password")} type="password" autoComplete="current-password"
            error={errors.password && t("common.required")} {...form.register("password", { required: true })} />
          {["mfa_required", "wrong_code"].includes((login.error as { code?: string } | null)?.code ?? "") && (
            <Field label={t("login.code")} inputMode="numeric" autoComplete="one-time-code" autoFocus {...form.register("code")} />
          )}
          <ErrorNote error={login.error} />
          <Button type="submit" className="w-full" disabled={login.isPending}>{t("login.submit")}</Button>
        </form>
        {!!demo.data?.accounts.length && (
          <div className="mt-6 border-t border-slate-200 pt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t("login.demo")}</p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {demo.data.accounts.map((a) => (
                <button key={a.login} type="button" disabled={login.isPending} title={a.name}
                  className="truncate rounded-xl border border-slate-200 px-2 py-2 text-sm font-medium text-slate-700 hover:border-brand-500 hover:bg-brand-50"
                  onClick={() => login.mutate({ email: a.login, password: a.login })}>{a.login}</button>
              ))}
            </div>
          </div>
        )}
      </Card>
    </main>
  );
}

export function ChangePassword() {
  const { t } = useT();
  const form = useForm<{ current_password: string; new_password: string }>();
  const change = useMutation({
    mutationFn: (values: { current_password: string; new_password: string }) => api("/auth/change-password", "POST", values),
  });
  const { errors } = form.formState;
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <h1 className="text-lg font-semibold">{t("password.title")}</h1>
        <p className="mb-4 text-sm text-slate-600">{t("password.hint")}</p>
        <form className="space-y-4" noValidate onSubmit={form.handleSubmit((v) => change.mutate(v))}>
          <Field label={t("password.current")} type="password" autoComplete="current-password"
            error={errors.current_password && t("common.required")} {...form.register("current_password", { required: true })} />
          <Field label={t("password.new")} type="password" autoComplete="new-password"
            error={errors.new_password && t("password.short")} {...form.register("new_password", { required: true, minLength: 10 })} />
          <ErrorNote error={change.error} />
          <Button type="submit" className="w-full" disabled={change.isPending}>{t("common.save")}</Button>
        </form>
      </Card>
    </main>
  );
}
