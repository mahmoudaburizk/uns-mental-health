import { useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

/** Small inline "Report" flow for a post or a comment. */
export default function ReportButton({ target }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [sent, setSent] = useState(false);

  if (sent) return <span className="text-xs text-emerald-700">{t("community.reported")}</span>;
  if (!open) {
    return (
      <button className="text-xs font-semibold text-stone-500 hover:text-red-700" onClick={() => setOpen(true)}>
        ⚑ {t("community.report")}
      </button>
    );
  }
  async function submit(e) {
    e.preventDefault();
    await api("/reports", { method: "POST", body: { ...target, reason } });
    setSent(true);
  }
  return (
    <form onSubmit={submit} className="mt-2 flex w-full flex-wrap gap-2">
      <input className="input flex-1" required maxLength={500} dir="auto" placeholder={t("community.report_reason")}
        value={reason} onChange={(e) => setReason(e.target.value)} />
      <button className="btn-danger">{t("community.report_send")}</button>
      <button type="button" className="btn-ghost" onClick={() => setOpen(false)}>{t("common.cancel")}</button>
    </form>
  );
}
