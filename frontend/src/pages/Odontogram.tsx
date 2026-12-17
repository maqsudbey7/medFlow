/** Interactive dental chart: drawn teeth, five selectable surfaces, findings and treatments
 * kept visually separate (surface colour = finding, ring/badge = treatment stage). */
import { Check, Minus, Plus, RotateCcw, X } from "lucide-react";
import { useRef, useState } from "react";
import { Badge, Ready, useAsk, useGet, useSend } from "../kit";
import { useMe } from "../lib/auth";
import { formatDate } from "../lib/format";
import { useT, type Key } from "../lib/i18n";
import { isUpper, PERMANENT, PRIMARY, sortSurfaces, surfaceLabel, surfaceRegions, SURFACES, toothKind, type Surface, type ToothKind } from "../lib/teeth";
import type { Patient } from "../lib/types";
import { Button, Card, ErrorNote, Field, Select } from "../ui";

type Finding = {
  id: string; tooth: number; surfaces: string; condition: string; color: string; marks_missing: boolean;
  note: string | null; author: string; created_at: string; retracted_at: string | null; retraction_reason: string | null;
};
type Condition = { id: string; name: string; color: string; marks_missing: boolean };
type Plan = { id: string; title: string; status: string; items: { id: string; name: string; tooth: number | null; status: string }[] };
type Stage = "proposed" | "approved" | "in_progress" | "completed";
type Treatment = { id: string; name: string; plan: string; stage: Stage };

// Side view, drawn for the upper jaw (roots up, crown down) in a 40×60 box.
const CROWN: Record<ToothKind, string> = {
  incisor: "M11 34 L29 34 Q31 46 31 56 Q20 59 9 56 Q9 46 11 34 Z",
  canine: "M10 34 L30 34 Q33 49 20 59 Q7 49 10 34 Z",
  premolar: "M8 34 L32 34 Q36 50 29 56 Q25 52 20 56 Q15 52 11 56 Q4 50 8 34 Z",
  molar: "M4 34 L36 34 Q40 50 34 56 Q30 52 27 56 Q23 52 20 56 Q16 52 13 56 Q9 52 6 56 Q0 50 4 34 Z",
};
const ROOT = (kind: ToothKind, upper: boolean) =>
  kind === "incisor" ? "M12 36 C13 22 17 8 20 6 C23 8 27 22 28 36 Z"
    : kind === "canine" ? "M12 36 C13 18 18 2 20 1 C23 3 28 18 28 36 Z"
      : kind === "premolar" ? (upper ? "M11 36 C11 20 14 7 17 5 C19 8 19 16 20 18 C21 16 21 8 23 5 C26 7 29 20 29 36 Z" : "M11 36 C12 20 17 6 20 4 C23 6 28 20 29 36 Z")
        : upper ? "M7 36 C5 22 7 9 10 6 C13 9 14 22 16 29 C17 16 18 8 20 5 C22 8 23 16 24 29 C26 22 27 9 30 6 C33 9 35 22 33 36 Z"
          : "M7 36 C4 22 6 8 11 5 C15 9 15 22 20 27 C25 22 25 9 29 5 C34 8 36 22 33 36 Z";

// Top view in a 40×36 box, cut into the five surfaces.
const OUTLINE: Record<ToothKind, string> = {
  incisor: "M6 18 C6 9 12 6 20 6 C28 6 34 9 34 18 C34 27 28 30 20 30 C12 30 6 27 6 18 Z",
  canine: "M20 3 C29 6 34 11 34 18 C34 27 28 32 20 32 C12 32 6 27 6 18 C6 11 11 6 20 3 Z",
  premolar: "M20 3 C30 3 35 8 35 18 C35 28 30 33 20 33 C10 33 5 28 5 18 C5 8 10 3 20 3 Z",
  molar: "M11 2 C16 5 24 5 29 2 C36 3 38 9 36 14 C38 18 38 22 36 24 C38 31 34 34 29 34 C24 31 16 31 11 34 C6 34 2 31 4 24 C2 22 2 18 4 14 C2 9 4 3 11 2 Z",
};
const REGIONS = {
  top: "0,0 40,0 27,12 13,12", right: "40,0 40,36 27,24 27,12", bottom: "40,36 0,36 13,24 27,24",
  left: "0,36 0,0 13,12 13,24", center: "13,12 27,12 27,24 13,24",
} as const;

const STAGE_RING: Record<Stage, string> = {
  proposed: "border-2 border-dashed border-blue-500", approved: "border-2 border-blue-600",
  in_progress: "border-2 border-orange-500 bg-orange-50", completed: "border-2 border-green-600 bg-green-50",
};

function ToothGlyph({ tooth, findings, stages, selected, surfaces, onTooth, onSurface, label }: {
  tooth: number; findings: Finding[]; stages: Set<Stage>; selected: boolean; surfaces: Set<Surface>;
  onTooth: () => void; onSurface?: (s: Surface) => void; label: string;
}) {
  const kind = toothKind(tooth);
  const upper = isUpper(tooth);
  const regions = surfaceRegions(tooth);
  const missing = findings.some((f) => f.marks_missing);
  // Newest finding wins per surface; findings without surfaces describe the whole tooth.
  const bySurface = new Map<Surface, string>();
  let whole: string | undefined;
  for (const f of findings) {
    if (f.marks_missing) continue;
    if (!f.surfaces) whole = f.color;
    for (const s of f.surfaces) bySurface.set(s as Surface, f.color);
  }
  const side = (
    <button type="button" onClick={onTooth} aria-pressed={selected} aria-label={label} title={label} className="block w-full">
      <svg viewBox="0 0 40 60" className="w-full" aria-hidden>
        <g transform={upper ? undefined : "translate(0 60) scale(1 -1)"} opacity={missing ? 0.18 : 1}>
          <path d={ROOT(kind, upper)} fill="url(#tooth-root)" stroke="#bfb39a" strokeWidth="0.8" />
          <path d={CROWN[kind]} fill="url(#tooth-crown)" stroke={whole ?? "#a99f88"} strokeWidth={whole ? 2.4 : 0.9} />
          {whole && <path d={CROWN[kind]} fill={whole} opacity="0.35" />}
        </g>
        {missing && <path d="M8 14 L32 46 M32 14 L8 46" stroke="#475569" strokeWidth="2.5" strokeLinecap="round" />}
      </svg>
    </button>
  );
  const top = (
    <svg viewBox="0 0 40 36" className="w-full" opacity={missing ? 0.25 : 1} aria-hidden>
      <clipPath id={`clip-${tooth}`}><path d={OUTLINE[kind]} /></clipPath>
      <g clipPath={`url(#clip-${tooth})`}>
        {(Object.keys(REGIONS) as (keyof typeof REGIONS)[]).map((region) => {
          const s = regions[region];
          const chosen = selected && surfaces.has(s);
          return (
            <polygon key={region} points={REGIONS[region]} data-surface={s} onClick={onSurface ? () => onSurface(s) : onTooth}
              fill={chosen ? "#2462e0" : bySurface.get(s) ?? "#fbf7ee"} fillOpacity={chosen ? 0.75 : 1}
              stroke="#a99f88" strokeWidth="0.7" className="cursor-pointer hover:brightness-90" />
          );
        })}
      </g>
      <path d={OUTLINE[kind]} fill="none" stroke="#8f8570" strokeWidth="1.1" />
    </svg>
  );
  const stage: Stage | undefined = (["in_progress", "approved", "proposed", "completed"] as Stage[]).find((s) => stages.has(s));
  const number = (
    <span className={`relative mx-auto flex h-6 w-7 items-center justify-center rounded-md text-xs font-bold tabular-nums ${selected ? "bg-brand-600 text-white" : "text-slate-700"} ${stage ? STAGE_RING[stage] : "border border-transparent"}`}>
      {tooth}
      {stages.has("completed") && <Check size={11} className="absolute -right-1.5 -top-1.5 rounded-full bg-green-600 p-px text-white" aria-hidden />}
    </span>
  );
  return (
    <div className={`min-w-0 flex-1 rounded-lg px-px py-1 ${selected ? "bg-brand-50 ring-2 ring-brand-500" : ""}`}>
      {upper ? <>{side}{top}{number}</> : <>{number}{top}{side}</>}
    </div>
  );
}

export function Odontogram({ patient }: { patient: Patient }) {
  const { t } = useT();
  const { can } = useMe();
  const editable = can("medical.edit", patient.branch_id);
  const records = useGet<Finding[]>(`/patients/${patient.id}/teeth`);
  const conditions = useGet<Condition[]>("/dental-conditions");
  const plans = useGet<Plan[]>(`/patients/${patient.id}/plans`);
  const [tooth, setTooth] = useState<number | null>(null);
  const [surfaces, setSurfaces] = useState<Set<Surface>>(new Set());
  const [primary, setPrimary] = useState(false);
  const [zoom, setZoom] = useState(1);
  const panel = useRef<HTMLDivElement>(null);

  const pick = (n: number, surface?: Surface) => {
    setSurfaces((current) => {
      const next = new Set(n === tooth ? current : []);
      if (surface) { if (next.has(surface)) next.delete(surface); else next.add(surface); }
      return next;
    });
    setTooth(n);
    if (window.matchMedia("(max-width: 1279px)").matches) setTimeout(() => panel.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  };
  const clear = () => { setTooth(null); setSurfaces(new Set()); };

  return (
    <Ready queries={[records, conditions, plans]}>{() => {
      const active = records.data!.filter((r) => !r.retracted_at);
      const treatments = new Map<number, Treatment[]>();
      for (const plan of plans.data!) {
        if (plan.status === "cancelled") continue;
        for (const item of plan.items) {
          if (!item.tooth || item.status === "cancelled") continue;
          const stage: Stage = item.status === "completed" ? "completed" : item.status === "in_progress" ? "in_progress" : plan.status === "approved" ? "approved" : "proposed";
          treatments.set(item.tooth, [...(treatments.get(item.tooth) ?? []), { id: item.id, name: item.name, plan: plan.title, stage }]);
        }
      }
      const set = primary ? PRIMARY : PERMANENT;
      const quadrant = (numbers: number[]) => (
        <div className="flex items-stretch gap-px">
          {numbers.map((n) => {
            const own = active.filter((r) => r.tooth === n);
            return (
              <ToothGlyph key={n} tooth={n} findings={own} selected={tooth === n} surfaces={surfaces}
                stages={new Set((treatments.get(n) ?? []).map((x) => x.stage))}
                label={`${t("teeth.tooth")} ${n}${own.length ? `: ${own.map((r) => r.condition).join(", ")}` : ""}`}
                onTooth={() => pick(n)} onSurface={editable ? (s) => pick(n, s) : undefined} />
            );
          })}
        </div>
      );
      const jaw = (title: Key, halves: number[][]) => (
        <div>
          <p className="mb-1 text-center text-[11px] font-semibold uppercase tracking-wider text-slate-400">{t(title)}</p>
          {/* two half-arches side by side; stacked on phones so no tooth is ever off screen */}
          <div className="grid gap-2 md:grid-cols-2 md:gap-4">{quadrant(halves[0])}{quadrant(halves[1])}</div>
        </div>
      );
      return (
        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
          <Card>
            <svg width="0" height="0" className="absolute" aria-hidden>
              <defs>
                <linearGradient id="tooth-crown" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0" stopColor="#ded5c0" /><stop offset="0.4" stopColor="#fffdf7" /><stop offset="1" stopColor="#d6ccb4" />
                </linearGradient>
                <linearGradient id="tooth-root" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0" stopColor="#d9cba8" /><stop offset="0.45" stopColor="#f6eed8" /><stop offset="1" stopColor="#cfc09b" />
                </linearGradient>
              </defs>
            </svg>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex rounded-xl bg-slate-100 p-1 text-sm font-medium">
                {[false, true].map((value) => (
                  <button key={String(value)} aria-pressed={primary === value} onClick={() => { setPrimary(value); clear(); }}
                    className={`rounded-lg px-3 py-1.5 ${primary === value ? "bg-white text-brand-700 shadow-sm" : "text-slate-500"}`}>
                    {t(value ? "chart.primary" : "chart.permanent")}
                  </button>
                ))}
              </div>
              <div className="flex gap-1">
                <Button variant="secondary" aria-label={t("chart.zoomOut")} disabled={zoom <= 1} onClick={() => setZoom(zoom - 0.25)}><Minus size={16} /></Button>
                <Button variant="secondary" aria-label={t("chart.zoomReset")} disabled={zoom === 1} onClick={() => setZoom(1)}><RotateCcw size={16} /></Button>
                <Button variant="secondary" aria-label={t("chart.zoomIn")} disabled={zoom >= 2} onClick={() => setZoom(zoom + 0.25)}><Plus size={16} /></Button>
              </div>
            </div>
            <div className={zoom > 1 ? "overflow-x-auto" : ""}>
              <div className={`mx-auto space-y-4 ${primary ? "max-w-xl" : ""}`} style={{ width: `${zoom * 100}%` }}>
                <div className="hidden justify-between text-xs font-medium text-slate-400 md:flex"><span>{t("chart.right")}</span><span>{t("chart.left")}</span></div>
                {jaw("chart.upper", set.upper)}
                <hr className="border-slate-200" />
                {jaw("chart.lower", set.lower)}
              </div>
            </div>
            <div className="mt-4 space-y-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
              <p className="flex flex-wrap items-center gap-x-4 gap-y-1">
                <span className="font-semibold">{t("chart.findings")}:</span>
                {conditions.data!.map((c) => (
                  <span key={c.id} className="flex items-center gap-1.5">
                    {c.marks_missing ? <X size={12} aria-hidden /> : <span className="h-3 w-3 rounded" style={{ backgroundColor: c.color }} />}{c.name}
                  </span>
                ))}
              </p>
              <p className="flex flex-wrap items-center gap-x-4 gap-y-1">
                <span className="font-semibold">{t("chart.treatment")}:</span>
                {(Object.keys(STAGE_RING) as Stage[]).map((s) => (
                  <span key={s} className="flex items-center gap-1.5"><span className={`h-3.5 w-4 rounded ${STAGE_RING[s]}`} />{t(`stage.${s}`)}</span>
                ))}
              </p>
              <p className="text-slate-400">{t("chart.review")}</p>
            </div>
          </Card>
          <div ref={panel} className="scroll-mt-20 xl:sticky xl:top-20">
            <ToothPanel key={tooth ?? 0} patient={patient} tooth={tooth} surfaces={surfaces} setSurfaces={setSurfaces} editable={editable}
              findings={records.data!.filter((r) => r.tooth === tooth)} treatments={treatments.get(tooth ?? 0) ?? []}
              conditions={conditions.data!} onClear={clear} />
          </div>
        </div>
      );
    }}</Ready>
  );
}

function ToothPanel({ patient, tooth, surfaces, setSurfaces, editable, findings, treatments, conditions, onClear }: {
  patient: Patient; tooth: number | null; surfaces: Set<Surface>; setSurfaces: (s: Set<Surface>) => void; editable: boolean;
  findings: Finding[]; treatments: Treatment[]; conditions: Condition[]; onClear: () => void;
}) {
  const { t } = useT();
  const send = useSend();
  const ask = useAsk();
  const [condition, setCondition] = useState("");
  const [note, setNote] = useState("");
  const [visit, setVisit] = useState("");
  const { can } = useMe();
  const visits = useGet<{ id: string; date: string; start: string; status: string }[]>(`/appointments?patient_id=${patient.id}`, editable && can("appointments.view"));
  if (!tooth) return <Card><p className="py-8 text-center text-sm text-slate-500">{t("teeth.hint")}</p></Card>;
  const current = findings.filter((f) => !f.retracted_at);
  const marks = conditions.find((c) => c.id === condition)?.marks_missing;
  const toggle = (s: Surface) => { const next = new Set(surfaces); if (next.has(s)) next.delete(s); else next.add(s); setSurfaces(next); };
  const save = async () => {
    try {
      await send.mutateAsync({ path: `/patients/${patient.id}/teeth`, body: { tooth, condition_id: condition, surfaces: marks ? "" : sortSurfaces(surfaces), note: note.trim() || null, appointment_id: visit || null } });
      setCondition(""); setNote(""); setSurfaces(new Set());
    } catch { /* shown below */ }
  };
  const retract = async (id: string) => {
    const reason = await ask.text(t("allergy.reason"));
    if (reason && reason.length >= 3) send.mutate({ path: `/teeth/${id}/retract`, body: { reason } });
  };
  const heading = "mb-1.5 mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400";
  return (
    <Card>
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-navy-900">{t("teeth.tooth")} {tooth}</h2>
          <p className="text-sm text-slate-500">{t(`kind.${toothKind(tooth)}`)} · {t(isUpper(tooth) ? "chart.upper" : "chart.lower")}</p>
        </div>
        <button onClick={onClear} aria-label={t("cal.close")} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"><X size={18} /></button>
      </div>

      <h3 className={heading}>{t("chart.current")}</h3>
      {current.length === 0 ? <p className="text-sm text-slate-500">{t("teeth.empty")}</p> : (
        <ul className="space-y-1.5">
          {current.map((f) => (
            <li key={f.id} className="flex items-start gap-2 rounded-lg border border-slate-200 p-2 text-sm">
              <span className="mt-1 h-3 w-3 shrink-0 rounded" style={{ backgroundColor: f.color }} />
              <span className="min-w-0 flex-1">
                <span className="font-medium">{f.condition}</span>{f.surfaces && ` · ${[...f.surfaces].map((s) => surfaceLabel(tooth, s as Surface)).join("")}`}
                <span className="block text-xs text-slate-500">{formatDate(f.created_at)} · {f.author}{f.note ? ` · ${f.note}` : ""}</span>
              </span>
              {editable && <button onClick={() => retract(f.id)} className="text-xs text-slate-500 underline">{t("allergy.retract")}</button>}
            </li>
          ))}
        </ul>
      )}

      {editable && (
        <>
          <h3 className={heading}>{t("chart.add")}</h3>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("teeth.condition")}>
            {conditions.map((c) => (
              <button key={c.id} type="button" aria-pressed={condition === c.id} onClick={() => setCondition(condition === c.id ? "" : c.id)}
                className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm ${condition === c.id ? "border-brand-600 bg-brand-50 font-semibold text-brand-700" : "border-slate-200 hover:bg-slate-50"}`}>
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: c.color }} />{c.name}
              </button>
            ))}
          </div>
          {!marks && (
            <>
              <p className="mt-3 text-sm font-medium text-slate-700">{t("chart.surfaces")}</p>
              <div className="mt-1 flex gap-1.5">
                {SURFACES.map((s) => (
                  <button key={s} type="button" aria-pressed={surfaces.has(s)} title={t(`surface.${surfaceLabel(tooth, s)}` as Key)} aria-label={t(`surface.${surfaceLabel(tooth, s)}` as Key)} onClick={() => toggle(s)}
                    className={`h-10 flex-1 rounded-lg border text-sm font-bold ${surfaces.has(s) ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200 text-slate-600 hover:bg-slate-50"}`}>
                    {surfaceLabel(tooth, s)}
                  </button>
                ))}
              </div>
              <p className="mt-1 text-xs text-slate-500">{surfaces.size ? [...surfaces].map((s) => t(`surface.${surfaceLabel(tooth, s)}` as Key)).join(", ") : t("chart.wholeTooth")}</p>
            </>
          )}
          {!!visits.data?.length && (
            <div className="mt-2"><Select label={t("teeth.visit")} value={visit} onChange={(e) => setVisit(e.target.value)}>
              <option value="">—</option>
              {visits.data.filter((v) => v.status !== "cancelled").map((v) => <option key={v.id} value={v.id}>{formatDate(v.date)} {v.start}</option>)}
            </Select></div>
          )}
          <div className="mt-2"><Field label={t("cal.note")} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} /></div>
          <div className="mt-3 flex gap-2">
            <Button onClick={save} disabled={!condition || send.isPending}>{t("common.save")}</Button>
            <Button variant="secondary" onClick={() => { setCondition(""); setNote(""); setSurfaces(new Set()); }}>{t("common.cancel")}</Button>
          </div>
        </>
      )}
      <ErrorNote error={send.error} />

      <h3 className={heading}>{t("chart.treatment")}</h3>
      {treatments.length === 0 ? <p className="text-sm text-slate-500">{t("plan.empty")}</p> : (
        <ul className="space-y-1.5 text-sm">
          {treatments.map((x) => (
            <li key={x.id} className="flex items-center justify-between gap-2">
              <span>{x.name}<span className="block text-xs text-slate-500">{x.plan}</span></span>
              <Badge tone={x.stage === "completed" ? "green" : x.stage === "in_progress" ? "amber" : "blue"}>{t(`stage.${x.stage}`)}</Badge>
            </li>
          ))}
        </ul>
      )}

      <h3 className={heading}>{t("teeth.history")}</h3>
      <ul className="space-y-1 text-xs text-slate-600">
        {findings.length === 0 && <li>{t("teeth.empty")}</li>}
        {findings.slice().reverse().map((f) => (
          <li key={f.id} className={f.retracted_at ? "text-slate-400" : ""}>
            {formatDate(f.created_at)} · <span className={f.retracted_at ? "line-through" : "font-medium"}>{f.condition} {f.surfaces}</span> · {f.author}
            {f.retracted_at && ` · ${t("allergy.retracted")}: ${f.retraction_reason}`}
          </li>
        ))}
      </ul>
    </Card>
  );
}
