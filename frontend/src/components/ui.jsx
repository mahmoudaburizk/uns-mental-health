// Small shared UI pieces and hooks.
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export const MOOD_EMOJI = { 1: "😞", 2: "🙁", 3: "😐", 4: "🙂", 5: "😄" };

export const EMOTION_STYLE = {
  sadness: "bg-sky-100 text-sky-800",
  anxiety: "bg-amber-100 text-amber-800",
  anger: "bg-red-100 text-red-800",
  stress: "bg-orange-100 text-orange-800",
  joy: "bg-emerald-100 text-emerald-800",
  neutral: "bg-stone-100 text-stone-700",
};

/** Load data from the API: const { data, loading, error, reload, setData } = useApi("/path"). */
export function useApi(path) {
  const [state, setState] = useState({ data: null, loading: Boolean(path), error: null });
  const load = useCallback(() => {
    if (!path) return;
    setState((s) => ({ ...s, loading: true, error: null }));
    api(path)
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((error) => setState({ data: null, loading: false, error }));
  }, [path]);
  useEffect(load, [load]);
  const setData = (fn) => setState((s) => ({ ...s, data: typeof fn === "function" ? fn(s.data) : fn }));
  return { ...state, reload: load, setData };
}

export function errorText(t, error) {
  if (!error) return "";
  if (error.status === 0) return t("common.network");
  return t("common.error");
}

export function Loading() {
  const { t } = useTranslation();
  return (
    <div className="flex items-center gap-3 py-10 justify-center text-stone-500" role="status">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      {t("common.loading")}
    </div>
  );
}

export function ErrorBox({ error, onRetry }) {
  const { t } = useTranslation();
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800" role="alert">
      <p>{errorText(t, error)}</p>
      {onRetry && (
        <button className="btn-ghost mt-3" onClick={onRetry}>{t("common.retry")}</button>
      )}
    </div>
  );
}

/** Renders loading / error states, then children(data). */
export function Async({ state, children }) {
  if (state.loading && !state.data) return <Loading />;
  if (state.error) return <ErrorBox error={state.error} onRetry={state.reload} />;
  if (!state.data) return null;
  return children(state.data);
}

export function PageTitle({ children, action }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-bold text-stone-900">{children}</h1>
      {action}
    </div>
  );
}

export function EmotionChip({ emotion }) {
  const { t } = useTranslation();
  if (!emotion) return null;
  return <span className={`chip ${EMOTION_STYLE[emotion]}`}>{t(`emotions.${emotion}`)}</span>;
}

export function StatusChip({ status }) {
  const { t } = useTranslation();
  const style = { open: "bg-red-100 text-red-800", reviewed: "bg-amber-100 text-amber-800", closed: "bg-stone-200 text-stone-700" };
  return <span className={`chip ${style[status]}`}>{t(`status.${status}`)}</span>;
}

export function Notice({ kind = "success", children }) {
  const style = kind === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-800";
  return <div className={`rounded-xl border p-3 text-sm ${style}`} role="status">{children}</div>;
}

export function ExerciseCard({ exercise, to }) {
  const { t } = useTranslation();
  return (
    <Link to={to} className="card block p-4 transition hover:border-brand-500 hover:shadow">
      <div className="mb-2 flex items-center gap-2">
        <span className="chip bg-brand-100 text-brand-800">{exercise.approach}</span>
        <span className="text-xs text-stone-500">{t("exercises.minutes", { n: exercise.duration_min })}</span>
      </div>
      <p className="font-semibold text-stone-900">{exercise.title}</p>
    </Link>
  );
}

export function CrisisBanner({ notice }) {
  const { t } = useTranslation();
  if (!notice) return null;
  return (
    <div className="rounded-2xl border-2 border-red-300 bg-red-50 p-4 text-red-900" role="alert">
      <p className="font-bold">{t("crisis.title")}</p>
      <p className="mt-1 text-sm">{notice.message}</p>
      {notice.hotlines?.length > 0 && (
        <div className="mt-2 text-sm">
          <span className="font-semibold">{t("crisis.hotlines")}: </span>
          <ul className="mt-1 list-disc ps-5">
            {notice.hotlines.map((h) => <li key={h} dir="auto">{h}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Today's date (YYYY-MM-DD) in the app timezone - must match the backend's APP_TIMEZONE. */
export const todayISO = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Cairo" }).format(new Date());
