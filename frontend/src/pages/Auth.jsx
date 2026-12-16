import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import { LanguageSwitcher, Logo } from "../components/Layout";
import { Notice } from "../components/ui";
import { homeFor, useAuth } from "../context/AuthContext";

// Shared frame for the login and register screens (logo, language switch, card).
function AuthShell({ title, children, footer }) {
  return (
    <div className="flex min-h-full flex-col items-center bg-gradient-to-b from-brand-50 to-stone-50 px-4 py-8">
      <div className="flex w-full max-w-md items-center justify-between">
        <Link to="/"><Logo /></Link>
        <LanguageSwitcher />
      </div>
      <div className="card mt-8 w-full max-w-md p-6">
        <h1 className="mb-6 text-2xl font-bold text-stone-900">{title}</h1>
        {children}
      </div>
      <p className="mt-4 text-sm text-stone-600">{footer}</p>
    </div>
  );
}

// Turn the server's error code into a friendly translated message.
function authError(t, err, isRegister) {
  if (err.status === 0) return t("common.network");
  if (err.status === 401) return t("auth.invalid_credentials");
  if (err.status === 403) return t("auth.disabled");
  if (err.status === 429) return t("common.too_many");
  if (isRegister && err.status === 400) return t("auth.email_taken");
  if (err.status === 422) return t("auth.check_details");
  return t("common.error");
}

// Login screen: sends email + password, then opens the right home page for the role.
export function Login() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = await login(form.email, form.password);
      navigate(homeFor(user.role), { replace: true });
    } catch (err) {
      setError(authError(t, err, false));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title={t("auth.login_title")}
      footer={<>{t("auth.no_account")} <Link to="/register" className="font-semibold text-brand-700">{t("nav.register")}</Link></>}
    >
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label className="label" htmlFor="email">{t("auth.email")}</label>
          <input id="email" type="email" dir="ltr" required autoComplete="email" className="input"
            value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </div>
        <div>
          <label className="label" htmlFor="password">{t("auth.password")}</label>
          <input id="password" type="password" dir="ltr" required autoComplete="current-password" className="input"
            value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </div>
        {error && <Notice kind="error">{error}</Notice>}
        <button className="btn-primary w-full py-3" disabled={busy}>{t("auth.submit_login")}</button>
      </form>
    </AuthShell>
  );
}

// Register screen: the user must accept the terms (not a replacement for a doctor).
export function Register() {
  const { t, i18n } = useTranslation();
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    email: "", password: "", display_name: "", language: i18n.language, accepted_terms: false,
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = await register(form);
      navigate(homeFor(user.role), { replace: true });
    } catch (err) {
      setError(authError(t, err, true));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title={t("auth.register_title")}
      footer={<>{t("auth.have_account")} <Link to="/login" className="font-semibold text-brand-700">{t("nav.login")}</Link></>}
    >
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label className="label" htmlFor="name">{t("auth.display_name")}</label>
          <input id="name" required maxLength={100} className="input" value={form.display_name} onChange={set("display_name")} />
        </div>
        <div>
          <label className="label" htmlFor="email">{t("auth.email")}</label>
          <input id="email" type="email" dir="ltr" required autoComplete="email" className="input" value={form.email} onChange={set("email")} />
        </div>
        <div>
          <label className="label" htmlFor="password">{t("auth.password")}</label>
          <input id="password" type="password" dir="ltr" required minLength={8} maxLength={72} autoComplete="new-password"
            className="input" value={form.password} onChange={set("password")} />
          <p className="mt-1 text-xs text-stone-500">{t("auth.password_hint")}</p>
        </div>
        <div>
          <label className="label" htmlFor="language">{t("auth.language")}</label>
          <select id="language" className="input" value={form.language} onChange={set("language")}>
            <option value="ar">العربية</option>
            <option value="en">English</option>
          </select>
        </div>
        <label className="flex items-start gap-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
          <input type="checkbox" required className="mt-1 h-4 w-4 accent-brand-700" checked={form.accepted_terms} onChange={set("accepted_terms")} />
          <span>{t("auth.accept_terms")}</span>
        </label>
        {error && <Notice kind="error">{error}</Notice>}
        <button className="btn-primary w-full py-3" disabled={busy}>{t("auth.submit_register")}</button>
      </form>
    </AuthShell>
  );
}
