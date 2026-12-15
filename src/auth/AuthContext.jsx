import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, tokenStore } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(tokenStore.get()));

  // On first load, confirm the stored token still works.
  useEffect(() => {
    if (!tokenStore.get()) return;
    api("/auth/profile/")
      .then(setUser)
      .catch(() => {
        tokenStore.clear();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  // api.js fires this when the session can't be refreshed any more.
  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener("auth:expired", onExpired);
    return () => window.removeEventListener("auth:expired", onExpired);
  }, []);

  const startSession = useCallback((data) => {
    tokenStore.set(data.token);
    setUser(data.user);
    return data.user;
  }, []);

  const login = useCallback(
    async (email, password) =>
      startSession(await api("/auth/login/", { method: "POST", body: { email, password }, auth: false })),
    [startSession]
  );

  // If the server requires email confirmation, registering doesn't log in (no token
  // comes back). Otherwise the new user is logged straight in.
  const register = useCallback(
    async (form) => {
      const res = await api("/auth/register/", { method: "POST", body: form, auth: false });
      if (res.token) startSession(res);
      return res;
    },
    [startSession]
  );

  // The emailed link logs the user straight in once confirmed.
  const verifyEmail = useCallback(
    async (token) =>
      startSession(await api(`/auth/verify-email/${encodeURIComponent(token)}/`, { method: "POST", auth: false })),
    [startSession]
  );

  const logout = useCallback(async () => {
    const refresh = tokenStore.get()?.refresh;
    try {
      if (refresh) await api("/auth/logout/", { method: "POST", body: { refresh } });
    } catch {
      /* logging out locally is what matters */
    }
    tokenStore.clear();
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, verifyEmail, logout }),
    [user, loading, login, register, verifyEmail, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
