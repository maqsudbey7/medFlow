import { createContext, useContext } from "react";
import type { Me } from "./types";

export const MeContext = createContext<Me | null>(null);

export function useMe() {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe outside of an authenticated page");
  /** UI visibility only. The API enforces every permission itself. */
  const can = (permission: string, branchId?: string) => {
    if (!(permission in me.permissions)) return false;
    const branches = me.permissions[permission];
    return branches === null || !branchId || branches.includes(branchId);
  };
  return { me, can };
}
