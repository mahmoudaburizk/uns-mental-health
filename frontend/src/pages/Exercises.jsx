import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Async, EmotionChip, ExerciseCard, PageTitle, useApi } from "../components/ui";
import { formatDate } from "../i18n";

const EMOTIONS = ["sadness", "anxiety", "anger", "stress", "joy", "neutral"];

// Library tab: all exercises, filtered by emotion.
function Library() {
  const { t } = useTranslation();
  const [emotion, setEmotion] = useState("");
  const state = useApi(`/exercises${emotion ? `?emotion=${emotion}` : ""}`);
  const chip = (value, label) => (
    <button key={value || "all"} onClick={() => setEmotion(value)}
      className={`chip px-3 py-1.5 text-sm ${emotion === value ? "bg-brand-700 text-white" : "bg-white text-stone-700 ring-1 ring-stone-300"}`}>
      {label}
    </button>
  );
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-2">
        {chip("", t("exercises.all"))}
        {EMOTIONS.map((e) => chip(e, t(`emotions.${e}`)))}
      </div>
      <Async state={state}>
        {(items) => (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((ex) => <ExerciseCard key={ex.id} exercise={ex} to={`/exercises/${ex.id}`} />)}
          </div>
        )}
      </Async>
    </>
  );
}

// "My exercises" tab: exercises recommended to the user and their status.
function Mine() {
  const { t } = useTranslation();
  const state = useApi("/me/exercises");

  async function complete(id) {
    const updated = await api(`/me/exercises/${id}/complete`, { method: "POST" });
    state.setData((list) => list.map((x) => (x.id === id ? updated : x)));
  }

  return (
    <Async state={state}>
      {(items) => items.length === 0 ? <p className="text-stone-500">{t("exercises.none")}</p> : (
        <ul className="space-y-2">
          {items.map((ue) => (
            <li key={ue.id} className="card flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <Link to={`/exercises/${ue.exercise.id}?ue=${ue.id}`} className="font-semibold text-stone-900 hover:text-brand-700">
                  {ue.exercise.title}
                </Link>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-stone-500">
                  <EmotionChip emotion={ue.exercise.target_emotion} />
                  <span>{formatDate(ue.completed_at || ue.recommended_at)}</span>
                </div>
              </div>
              {ue.status === "completed" ? (
                <span className="chip bg-emerald-100 text-emerald-800">✓ {t("exercises.completed")}</span>
              ) : (
                <button className="btn-ghost" onClick={() => complete(ue.id)}>{t("exercises.mark_complete")}</button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Async>
  );
}

// Exercises screen with two tabs: library and my exercises.
export default function Exercises() {
  const { t } = useTranslation();
  const [tab, setTab] = useState("library");
  const tabClass = (k) => `rounded-lg px-4 py-2 text-sm font-semibold ${tab === k ? "bg-white shadow-sm text-brand-800" : "text-stone-600"}`;
  return (
    <div>
      <PageTitle>{t("exercises.title")}</PageTitle>
      <div className="mb-5 inline-flex rounded-xl bg-stone-200/70 p-1" role="tablist">
        <button role="tab" aria-selected={tab === "library"} className={tabClass("library")} onClick={() => setTab("library")}>{t("exercises.library")}</button>
        <button role="tab" aria-selected={tab === "mine"} className={tabClass("mine")} onClick={() => setTab("mine")}>{t("exercises.mine")}</button>
      </div>
      {tab === "library" ? <Library /> : <Mine />}
    </div>
  );
}
