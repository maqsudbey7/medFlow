import { useState } from "react";
import { useSend } from "../kit";
import { useT } from "../lib/i18n";
import type { Branch, Role, StaffUser } from "../lib/types";
import { Button, ErrorNote, Select } from "../ui";

/** Shows every (role, branch) pair; nothing is removed unless its row is removed. */
export function RoleEditor({ user, roles, branches, onClose }: {
  user: StaffUser; roles: Role[]; branches: Branch[]; onClose: () => void;
}) {
  const { t, lang } = useT();
  const [rows, setRows] = useState(user.assignments);
  const send = useSend();
  const save = async () => {
    try {
      await send.mutateAsync({ path: `/users/${user.id}/roles`, method: "PUT", body: { expected: user.assignments, assignments: rows } });
      onClose();
    } catch { /* shown below */ }
  };
  const patch = (i: number, value: Partial<StaffUser["assignments"][number]>) => setRows(rows.map((r, j) => (i === j ? { ...r, ...value } : r)));
  return (
    <div className="w-full space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
      <p className="text-sm font-semibold">{t("staff.assignments")}</p>
      {rows.map((row, i) => (
        <div key={i} className="flex flex-wrap items-end gap-2">
          <div className="min-w-40 flex-1">
            <Select label={t("staff.role")} value={row.role_id} onChange={(e) => patch(i, { role_id: e.target.value })}>
              {roles.map((r) => <option key={r.id} value={r.id}>{r[`name_${lang}`]}</option>)}
            </Select>
          </div>
          <div className="min-w-40 flex-1">
            <Select label={t("patient.branch")} value={row.branch_id ?? ""} onChange={(e) => patch(i, { branch_id: e.target.value || null })}>
              <option value="">{t("common.allBranches")}</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </Select>
          </div>
          <Button variant="danger" disabled={rows.length === 1} onClick={() => setRows(rows.filter((_, j) => j !== i))}>{t("set.remove")}</Button>
        </div>
      ))}
      <ErrorNote error={send.error} />
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => setRows([...rows, { role_id: roles[0].id, branch_id: null }])}>+ {t("staff.addAssignment")}</Button>
        <Button onClick={save} disabled={send.isPending}>{t("common.save")}</Button>
        <Button variant="secondary" onClick={onClose}>{t("common.cancel")}</Button>
      </div>
    </div>
  );
}
