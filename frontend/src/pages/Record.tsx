/** Medical record entries, consents, warnings and activity of one patient. */
import { AlertTriangle } from "lucide-react";
import { Badge, QuickForm, Ready, Section, useAsk, useGet, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import type { Allergy, Patient } from "../lib/types";
import { Button, Empty, ErrorNote } from "../ui";

type Entry = { id: string; kind: string; title: string; details: string | null; author: string; created_at: string; retracted_at: string | null; retraction_reason: string | null };
type Consent = { id: string; kind: string; method: string; note: string | null; author: string; created_at: string; revoked_at: string | null; revocation_reason: string | null };

const KINDS = ["condition", "medication", "history", "note"] as const;

function useWithdraw(prefix: string) {
  const send = useSend();
  const ask = useAsk();
  const { t } = useT();
  return {
    send,
    run: async (id: string, action: string) => {
      const reason = await ask.text(t("allergy.reason"));
      if (reason && reason.length >= 3) send.mutate({ path: `/patients/${prefix}/${id}/${action}`, body: { reason } });
    },
  };
}

export function MedicalRecord({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const editable = can("medical.edit", patient.branch_id);
  const list = useGet<Entry[]>(`/patients/${patient.id}/record`);
  const add = useSend();
  const retract = useWithdraw("record");
  return (
    <Ready queries={[list]}>{() => (
      <>
        <ErrorNote error={retract.send.error} />
        <div className="grid gap-x-4 lg:grid-cols-2">
          {KINDS.map((kind) => (
            <Section key={kind} title={t(`record.${kind}`)}>
              {list.data!.filter((e) => e.kind === kind).length === 0 ? <Empty text={t("teeth.empty")} /> : (
                <ul className="space-y-2">
                  {list.data!.filter((e) => e.kind === kind).map((e) => (
                    <li key={e.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                      <p className={e.retracted_at ? "text-slate-400 line-through" : "font-medium"}>{e.title}</p>
                      {e.details && <p className="whitespace-pre-wrap text-slate-600">{e.details}</p>}
                      <p className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                        <span>{formatDate(e.created_at)} · {e.author}{e.retracted_at ? ` · ${t("allergy.retracted")}: ${e.retraction_reason}` : ""}</span>
                        {editable && !e.retracted_at && <button className="underline" onClick={() => retract.run(e.id, "retract")}>{t("allergy.retract")}</button>}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
              {editable && (
                <div className="mt-3"><QuickForm busy={add.isPending}
                  fields={[{ name: "title", label: "record.title" }, { name: "details", label: "cal.note", optional: true }]}
                  onSubmit={(body) => add.mutateAsync({ path: `/patients/${patient.id}/record`, body: { ...body, kind } })} /></div>
              )}
            </Section>
          ))}
        </div>
        <ErrorNote error={add.error} />
      </>
    )}</Ready>
  );
}

export function Consents({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const editable = can("patients.edit", patient.branch_id);
  const list = useGet<Consent[]>(`/patients/${patient.id}/consents`);
  const add = useSend();
  const revoke = useWithdraw("consents");
  return (
    <Section title={t("consent.title")}>
      <ErrorNote error={list.error ?? revoke.send.error} />
      {list.data?.length === 0 && <Empty text={t("consent.none")} />}
      <ul className="space-y-2">
        {list.data?.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-sm">
            <span>
              <span className="font-medium">{t(`consent.${c.kind}` as Key)}</span> · {t(`consent.${c.method}` as Key)}
              <span className="block text-xs text-slate-500">{formatDate(c.created_at)} · {c.author}{c.note ? ` · ${c.note}` : ""}{c.revoked_at ? ` · ${c.revocation_reason}` : ""}</span>
            </span>
            {c.revoked_at ? <Badge>{t("consent.revoked")}</Badge> : editable && <Button variant="secondary" onClick={() => revoke.run(c.id, "revoke")}>{t("consent.revoke")}</Button>}
          </li>
        ))}
      </ul>
      {editable && (
        <div className="mt-3"><QuickForm busy={add.isPending} error={add.error}
          fields={[
            { name: "kind", label: "consent.kind", options: (["treatment", "data", "marketing"] as const).map((k) => [k, t(`consent.${k}`)]) },
            { name: "method", label: "consent.method", options: (["written", "verbal"] as const).map((k) => [k, t(`consent.${k}`)]) },
            { name: "note", label: "cal.note", optional: true },
          ]}
          onSubmit={(body) => add.mutateAsync({ path: `/patients/${patient.id}/consents`, body })} /></div>
      )}
    </Section>
  );
}

/** Allergies and existing conditions, shown on top of the profile to clinicians only. */
export function Warnings({ patient }: { patient: Patient }) {
  const { t } = useT();
  const allergies = useGet<Allergy[]>(`/patients/${patient.id}/allergies`);
  const entries = useGet<Entry[]>(`/patients/${patient.id}/record`);
  const items = [
    ...(allergies.data ?? []).filter((a) => !a.retracted_at).map((a) => `${t("allergy.substance")}: ${a.substance}`),
    ...(entries.data ?? []).filter((e) => e.kind === "condition" && !e.retracted_at).map((e) => e.title),
  ];
  if (!items.length) return null;
  return (
    <div role="alert" className="mb-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
      <AlertTriangle size={18} className="mt-0.5 shrink-0" aria-hidden />
      <p><span className="font-semibold">{t("record.warnings")}: </span>{items.join(" · ")}</p>
    </div>
  );
}

export function Activity({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { me } = useMe();
  const list = useGet<{ id: string; action: string; created_at: string; user_name: string | null }[]>(`/patients/${patient.id}/activity`);
  const time = new Intl.DateTimeFormat("ru-RU", { timeZone: me.clinic.timezone, dateStyle: "short", timeStyle: "short" });
  return (
    <Ready queries={[list]}>{() => (
      <Section title={t("tab.activity")}>
        <ul className="divide-y divide-slate-100 text-sm">
          {list.data!.map((l) => (
            <li key={l.id} className="flex flex-wrap justify-between gap-2 py-2">
              <span>{t(`audit.${l.action}` as Key) || l.action}</span>
              <span className="text-xs text-slate-500">{time.format(new Date(l.created_at))} · {l.user_name ?? "—"}</span>
            </li>
          ))}
        </ul>
      </Section>
    )}</Ready>
  );
}
