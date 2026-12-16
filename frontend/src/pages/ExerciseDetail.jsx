import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { Async, EmotionChip, Notice, errorText, useApi } from "../components/ui";

// Exercise screen: shows the steps; "ue" in the URL means it was recommended in chat.
export default function ExerciseDetail() {
  const { t } = useTranslation();
  const { id } = useParams();
  const [params] = useSearchParams();
  const ue = params.get("ue");
  const state = useApi(`/exercises/${id}`);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  // Mark a recommended exercise as done, or log a new one picked from the library.
  async function markDone() {
    setError("");
    try {
      if (ue) await api(`/me/exercises/${ue}/complete`, { method: "POST" });
      else await api("/me/exercises", { method: "POST", body: { exercise_id: Number(id) } });
      setDone(true);
    } catch (err) {
      setError(errorText(t, err));
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Link to="/exercises" className="text-sm font-semibold text-brand-700">← {t("exercises.back")}</Link>
      <Async state={state}>
        {(ex) => (
          <article className="card mt-4 p-6">
            <div className="flex flex-wrap items-center gap-2">
              <span className="chip bg-brand-100 text-brand-800">{ex.approach}</span>
              <span className="text-sm text-stone-500">{t("exercises.minutes", { n: ex.duration_min })}</span>
              <span className="text-sm text-stone-500">· {t("exercises.for", { emotion: "" })}</span>
              <EmotionChip emotion={ex.target_emotion} />
            </div>
            <h1 className="mt-3 text-2xl font-bold text-stone-900">{ex.title}</h1>
            <h2 className="mt-6 mb-3 font-semibold text-stone-700">{t("exercises.steps")}</h2>
            <ol className="space-y-3">
              {ex.steps.map((step, i) => (
                <li key={i} className="flex gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-100 text-sm font-bold text-brand-800">{i + 1}</span>
                  <span className="pt-0.5 leading-relaxed">{step}</span>
                </li>
              ))}
            </ol>
            <div className="mt-8">
              {done ? (
                <Notice>✓ {t("exercises.logged")}</Notice>
              ) : (
                <button className="btn-primary w-full py-3" onClick={markDone}>
                  {ue ? t("exercises.mark_complete") : t("exercises.done_it")}
                </button>
              )}
              {error && <div className="mt-2"><Notice kind="error">{error}</Notice></div>}
            </div>
          </article>
        )}
      </Async>
    </div>
  );
}
