import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setUnauthorizedHandler } from "../api/client";
import { setLanguage } from "../i18n";

const AuthContext = createContext(null);

export const homeFor = (role) =>
  role === "therapist" ? "/therapist" : role === "admin" ? "/admin-home" : "/dashboard";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // The session cookie is httpOnly, so ask the server whether we are logged in.
  const [loading, setLoading] = useState(true);

  // Session expired or rejected: forget the user locally (the cookie is already invalid).
  const dropSession = useCallback(() => setUser(null), []);

  const logout = useCallback(() => {
    setUser(null);
    api("/auth/logout", { method: "POST", auth: false }).catch(() => {});  // server clears the cookie
  }, []);

  const applySession = useCallback((data) => {
    setUser(data.user);
    setLanguage(data.user.language);
    return data.user;
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(dropSession);
    api("/auth/me", { auth: false })
      .then((u) => {
        setUser(u);
        setLanguage(u.language);
      })
      .catch(dropSession)
      .finally(() => setLoading(false));
  }, [dropSession]);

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
