import { useMutation } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { api } from "../lib/api";
import { useT } from "../lib/i18n";
import { Button, Card, ErrorNote, Field } from "../ui";

export function Login({ onDone }: { onDone: () => void }) {
  const { t, lang, setLang } = useT();
  const form = useForm<{ email: string; password: string }>({ defaultValues: { email: "", password: "" } });
  const login = useMutation({
    mutationFn: (values: { email: string; password: string }) => api("/auth/login", "POST", values),
    onSuccess: onDone,
  });
  const { errors } = form.formState;
  return (
    <main className="flex min-h-screen items-center justify-center bg-navy-900 p-4">
      <Card className="w-full max-w-sm">
        <p className="text-2xl font-semibold text-navy-900">MedFlow</p>
        <h1 className="mb-4 text-sm text-slate-600">{t("login.title")}</h1>
        <form className="space-y-4" noValidate onSubmit={form.handleSubmit((v) => login.mutate(v))}>
          <Field label={t("login.email")} type="email" autoComplete="username" autoFocus
            error={errors.email && t("common.required")} {...form.register("email", { required: true })} />
          <Field label={t("login.password")} type="password" autoComplete="current-password"
            error={errors.password && t("common.required")} {...form.register("password", { required: true })} />
          <ErrorNote error={login.error} />
          <Button type="submit" className="w-full" disabled={login.isPending}>{t("login.submit")}</Button>
        </form>
        <button className="mt-4 text-xs text-brand-700 underline" onClick={() => setLang(lang === "uz" ? "ru" : "uz")}>
          {lang === "uz" ? "Русский" : "O‘zbekcha"}
        </button>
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
