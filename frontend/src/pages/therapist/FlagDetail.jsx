import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { Async, EmotionChip, Notice, StatusChip, errorText, useApi } from "../../components/ui";
import { formatDateTime } from "../../i18n";

// One risk case for the therapist: chat transcript (flagged message in red) and a reply box.
export default function FlagDetail() {
  const { t } = useTranslation();
  const { id } = useParams();
  const state = useApi(`/therapist/flags/${id}`);
  const [reply, setReply] = useState("");
  const [status, setStatus] = useState(null);

  useEffect(() => { if (state.data) setReply(state.data.therapist_reply || ""); }, [state.data?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Save the therapist's reply and change the case status (reviewed / closed).
  async function save(newStatus) {
    setStatus(null);
    try {
      const updated = await api(`/therapist/flags/${id}`, { method: "PATCH", body: { status: newStatus, reply: reply || null } });
      state.setData(updated);
      setStatus({ kind: "success", text: t("therapist.saved") });
    } catch (err) {
      setStatus({ kind: "error", text: errorText(t, err) });
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <Link to="/therapist" className="text-sm font-semibold text-brand-700">← {t("therapist.back")}</Link>
      <Async state={state}>
        {(f) => (
          <div className="mt-4 space-y-6">
            <section className="card">
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <StatusChip status={f.status} />
                <span><b>{t("therapist.user")}:</b> <span dir="ltr">{f.user_alias}</span></span>
                <span><b>{t("therapist.language")}:</b> {f.user_language === "ar" ? "العربية" : "English"}</span>
                <span><b>{t("therapist.source")}:</b> {t(`source.${f.source}`)}</span>
                <span className="ms-auto text-xs text-stone-500">{formatDateTime(f.created_at)}</span>
              </div>
              <p className="mt-3 text-xs text-stone-500">🔒 {t("therapist.privacy")}</p>
            </section>

            <section className="card">
              <h2 className="mb-4 font-bold">{t("therapist.transcript")}</h2>
              <ol className="space-y-3">
                {f.messages.map((m) => {
                  const flagged = m.id === f.trigger_message_id;
                  return (
                    <li key={m.id} className={`rounded-xl p-3 ${flagged ? "border-2 border-red-300 bg-red-50" : m.sender === "user" ? "bg-brand-50" : "bg-stone-50"}`}>
                      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-stone-500">
                        <b className="text-stone-700">{m.sender === "user" ? t("therapist.user_msg") : t("therapist.bot_msg")}</b>
                        {m.sender === "user" && <EmotionChip emotion={m.emotion} />}
                        {flagged && <span className="chip bg-red-200 text-red-900">⚠ {t("therapist.flagged")}</span>}
                        <span className="ms-auto">{formatDateTime(m.created_at)}</span>
                      </div>
                      <p className="whitespace-pre-wrap text-sm" dir="auto">{m.content}</p>
                    </li>
                  );
                })}
              </ol>
            </section>

            <section className="card space-y-3">
              <label className="label" htmlFor="reply">{t("therapist.reply_label")}</label>
              <textarea id="reply" rows={4} maxLength={4000} dir="auto" className="input"
                placeholder={t("therapist.reply_placeholder")} value={reply} onChange={(e) => setReply(e.target.value)} />
              {status && <Notice kind={status.kind}>{status.text}</Notice>}
              <div className="flex flex-wrap gap-2">
                <button className="btn-primary" onClick={() => save("reviewed")}>{t("therapist.mark_reviewed")}</button>
                <button className="btn-ghost" onClick={() => save("closed")}>{t("therapist.close")}</button>
              </div>
            </section>
          </div>
        )}
      </Async>
    </div>
  );
}
