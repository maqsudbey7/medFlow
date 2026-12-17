import { MutationCache, QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "./index.css";
import { api, ApiError, setCsrfToken } from "./lib/api";
import { MeContext } from "./lib/auth";
import { BranchContext } from "./lib/branch";
import { LangContext, type Lang } from "./lib/i18n";
import type { Me } from "./lib/types";
import { ChangePassword, Login } from "./pages/Auth";
import { Shell } from "./Shell";
import { ErrorNote, Loading } from "./ui";

const queryClient: QueryClient = new QueryClient({
  defaultOptions: { queries: { retry: (count, error) => count < 2 && (error as ApiError).status === 0 } },
  mutationCache: new MutationCache({ onSuccess: () => {
    window.dispatchEvent(new Event("medflow:saved"));
    return queryClient.invalidateQueries();
  } }),
});

function Session() {
  const client = useQueryClient();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const data = await api<Me>("/auth/me");
      setCsrfToken(data.csrf_token);
      return data;
    },
  });
  useEffect(() => {
    const onExpired = () => window.location.assign("/");
    window.addEventListener("medflow:unauthorized", onExpired);
    return () => window.removeEventListener("medflow:unauthorized", onExpired);
  }, []);

  if (me.isPending) return <div className="mx-auto max-w-md p-10"><Loading /></div>;
  if ((me.error as ApiError | null)?.status === 401)
    return <Login onDone={() => client.resetQueries({ queryKey: ["me"] })} />;
  if (!me.data) return <div className="mx-auto max-w-md p-10"><ErrorNote error={me.error} onRetry={() => me.refetch()} /></div>;
  return (
    <MeContext.Provider value={me.data}>
      {me.data.user.must_change_password ? <ChangePassword /> : <Shell />}
    </MeContext.Provider>
  );
}

function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("medflow.lang") === "ru" ? "ru" : "uz"));
  const [branch, setBranch] = useState(() => localStorage.getItem("medflow.branch") ?? "");
  useEffect(() => localStorage.setItem("medflow.branch", branch), [branch]);
  useEffect(() => { localStorage.setItem("medflow.lang", lang); document.documentElement.lang = lang; }, [lang]);
  return (
    <LangContext.Provider value={{ lang, setLang }}>
      <BranchContext.Provider value={{ branch, setBranch }}>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter><Session /></BrowserRouter>
        </QueryClientProvider>
      </BranchContext.Provider>
    </LangContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
