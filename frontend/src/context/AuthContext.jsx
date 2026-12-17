import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setUnauthorizedHandler, tokenStore } from "../api/client";
import { setLanguage } from "../i18n";

const AuthContext = createContext(null);

export const homeFor = (role) =>
  role === "therapist" ? "/therapist" : role === "admin" ? "/admin-home" : "/dashboard";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(tokenStore.get()));

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  const applySession = useCallback((data) => {
    tokenStore.set(data.access_token);
    setUser(data.user);
    setLanguage(data.user.language);
    return data.user;
  }, []);

  // The token is shared by every tab. When another tab logs in or out as someone else,
  // reload so this tab does not keep showing the old account's pages (that caused 403s).
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === null || e.key === "uns_token") window.location.reload();
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!tokenStore.get()) return;
    api("/auth/me")
      .then((u) => {
        setUser(u);
        setLanguage(u.language);
      })
      .catch(logout)
      .finally(() => setLoading(false));
  }, [logout]);

  const value = useMemo(
    () => ({
      user,
      loading,
      logout,
      setUser,
      login: async (email, password) =>
        applySession(await api("/auth/login", { method: "POST", body: { email, password }, auth: false })),
      register: async (form) =>
        applySession(await api("/auth/register", { method: "POST", body: form, auth: false })),
      changeLanguage: async (lng) => {
        setLanguage(lng);
        if (user) setUser(await api("/users/me", { method: "PATCH", body: { language: lng } }));
      },
    }),
    [user, loading, logout, applySession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
