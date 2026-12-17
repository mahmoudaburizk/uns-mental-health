import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { MOOD_EMOJI, Notice, PageTitle, errorText, todayISO, useApi } from "../components/ui";
import { formatDate } from "../i18n";

// Mood screen: pick today's mood (1-5) with an optional note, and see the last 14 days.
export default function Mood() {
  const { t } = useTranslation();
  const history = useApi("/mood?days=14");
  const today = history.data?.find((m) => m.entry_date === todayISO());
  const [score, setScore] = useState(null);
  const [note, setNote] = useState("");
  const [status, setStatus] = useState(null);

  useEffect(() => {
    if (today) { setScore(today.score); setNote(today.note || ""); }
  }, [today?.entry_date]); // eslint-disable-line react-hooks/exhaustive-deps

  // Save today's mood (one entry per day; saving again updates it).
  async function save(e) {
    e.preventDefault();
    setStatus(null);
    try {
      const saved = await api("/mood/today", { method: "PUT", body: { score, note: note || null } });
      history.setData((list) => [...(list || []).filter((m) => m.entry_date !== saved.entry_date), saved]);
      setStatus({ kind: "success", text: t("mood.saved") });
    } catch (err) {
      setStatus({ kind: "error", text: errorText(t, err) });
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle>{t("mood.title")}</PageTitle>
      <form onSubmit={save} className="card space-y-5 p-6">
        <p className="text-lg font-semibold">{t("mood.question")}</p>
        <div className="grid grid-cols-5 gap-2" role="radiogroup">
          {[1, 2, 3, 4, 5].map((s) => (
            <button type="button" key={s} role="radio" aria-checked={score === s} onClick={() => setScore(s)}
              className={`flex flex-col items-center gap-1 rounded-2xl border-2 p-3 transition ${
                score === s ? "border-brand-600 bg-brand-50" : "border-stone-200 hover:border-stone-300"}`}>
              <span className="text-3xl" aria-hidden>{MOOD_EMOJI[s]}</span>
              <span className="text-xs font-semibold text-stone-600">{t(`mood.s${s}`)}</span>
            </button>
          ))}
        </div>
        <div>
          <label className="label" htmlFor="note">{t("mood.note")}</label>
          <textarea id="note" rows={3} maxLength={1000} dir="auto" className="input" value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        {status && <Notice kind={status.kind}>{status.text}</Notice>}
        <button className="btn-primary w-full py-3" disabled={!score}>{today ? t("mood.update") : t("mood.save")}</button>
      </form>

      <h2 className="mt-8 mb-3 font-semibold text-stone-700">{t("mood.history")}</h2>
      {history.data?.length === 0 && <p className="text-sm text-stone-500">{t("mood.none")}</p>}
      <ul className="space-y-2">
        {[...(history.data || [])].reverse().map((m) => (
          <li key={m.entry_date} className="card flex items-center gap-4 p-3">
            <span className="text-2xl" aria-hidden>{MOOD_EMOJI[m.score]}</span>
            <div className="min-w-0">
              <p className="text-sm font-semibold">{formatDate(m.entry_date + "T12:00:00")} · {t(`mood.s${m.score}`)}</p>
              {m.note && <p className="truncate text-sm text-stone-600" dir="auto">{m.note}</p>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
