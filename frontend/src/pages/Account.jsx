import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { Notice, PageTitle, StatusChip, errorText, useApi } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { formatDateTime, setLanguage } from "../i18n";

// Account screen: therapist replies, profile settings and account deletion.
export default function Account() {
  const { t } = useTranslation();
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();
  const flags = useApi("/users/me/flags");
  const [form, setForm] = useState({ display_name: user.display_name, language: user.language });
  const [status, setStatus] = useState(null);

  // Save the new display name / language and switch the app language.
  async function save(e) {
    e.preventDefault();
    try {
      const u = await api("/users/me", { method: "PATCH", body: form });
      setUser(u);
      setLanguage(u.language);
      setStatus({ kind: "success", text: t("account.saved") });
    } catch (err) {
      setStatus({ kind: "error", text: errorText(t, err) });
    }
  }

  // Delete the account after the user confirms, then sign out.
  async function remove() {
    if (!window.confirm(t("account.delete_confirm"))) return;
    await api("/users/me", { method: "DELETE" });
    logout();
    navigate("/", { replace: true });
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageTitle>{t("account.title")}</PageTitle>

      <section className="card">
        <h2 className="mb-4 font-bold">💌 {t("account.replies")}</h2>
        {flags.data?.length === 0 && <p className="text-sm text-stone-500">{t("account.no_replies")}</p>}
        <ul className="space-y-3">
          {flags.data?.map((f) => (
            <li key={f.id} className="rounded-xl bg-stone-50 p-3">
              <div className="flex items-center justify-between gap-2">
                <StatusChip status={f.status} />
                <span className="text-xs text-stone-500">{formatDateTime(f.reviewed_at || f.created_at)}</span>
              </div>
              <p className="mt-2 whitespace-pre-wrap text-sm" dir="auto">{f.therapist_reply || t("account.pending")}</p>
            </li>
          ))}
        </ul>
      </section>

      <form onSubmit={save} className="card space-y-4">
        <h2 className="font-bold">{t("account.profile")}</h2>
        <div>
          <label className="label" htmlFor="name">{t("auth.display_name")}</label>
          <input id="name" required maxLength={100} className="input" value={form.display_name}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
        </div>
        <div>
          <label className="label" htmlFor="lang">{t("auth.language")}</label>
          <select id="lang" className="input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
            <option value="ar">العربية</option>
            <option value="en">English</option>
          </select>
        </div>
        <div>
          <p className="label">{t("account.alias")}</p>
          <p className="rounded-xl bg-stone-100 px-3 py-2 text-sm" dir="ltr">{user.anon_alias}</p>
        </div>
        <div>
          <p className="label">{t("auth.email")}</p>
          <p className="rounded-xl bg-stone-100 px-3 py-2 text-sm" dir="ltr">{user.email}</p>
        </div>
        {status && <Notice kind={status.kind}>{status.text}</Notice>}
        <button className="btn-primary">{t("account.save")}</button>
      </form>

      <section className="card border-red-200">
        <h2 className="font-bold text-red-800">{t("account.delete_title")}</h2>
        <p className="mt-2 text-sm text-stone-600">{t("account.delete_d")}</p>
        <button className="btn-danger mt-4" onClick={remove}>{t("account.delete_btn")}</button>
      </section>
    </div>
  );
}
