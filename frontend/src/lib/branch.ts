import { createContext, useContext } from "react";

/** The branch picked in the sidebar; "" means all (or the first one where a single one is needed). */
export const BranchContext = createContext<{ branch: string; setBranch: (id: string) => void }>({ branch: "", setBranch: () => {} });
export const useSelectedBranch = () => useContext(BranchContext);
