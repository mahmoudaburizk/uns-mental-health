import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { Async, Notice, PageTitle, StatusChip, useApi } from "../../components/ui";
import { notificationState } from "../../components/useFlagQueue";
import { formatDateTime, formatWaiting } from "../../i18n";

const REFRESH_MS = 30_000;

function AlertsToggle() {
  const { t } = useTranslation();
  const [state, setState] = useState(notificationState());
  if (state === "unsupported") return null;
  if (state === "granted") return <p className="mb-4 text-sm text-emerald-700">🔔 {t("therapist.alerts_enabled")}</p>;
  if (state === "denied") return <p className="mb-4 text-sm text-stone-500">{t("therapist.alerts_blocked")}</p>;
  return (
    <button className="btn-ghost mb-4" onClick={() => Notification.requestPermission().then(setState)}>
      🔔 {t("therapist.alerts_on")}
    </button>
  );
}

// Therapist screen: list of risk cases detected in users' chats.
export default function Flags() {
  const { t } = useTranslation();
  const [status, setStatus] = useState("open");
  const state = useApi(`/therapist/flags?status=${status}`);
  const queue = useApi("/therapist/queue");
  const [now, setNow] = useState(() => Date.now());
  const { reload } = state;
  const reloadQueue = queue.reload;

  // Keep the list and waiting times fresh while the page is open.
  useEffect(() => {
    const id = setInterval(() => {
      setNow(Date.now());
      reload();
      reloadQueue();
    }, REFRESH_MS);
    return () => clearInterval(id);
  }, [reload, reloadQueue]);

  const target = queue.data?.target_minutes ?? 60;
  const tab = (s) => `rounded-lg px-4 py-2 text-sm font-semibold ${status === s ? "bg-white shadow-sm text-brand-800" : "text-stone-600"}`;

  return (
    <div>
      <PageTitle>{t("therapist.title")}</PageTitle>
      <AlertsToggle />
      {queue.data?.overdue_count > 0 && (
        <div className="mb-4">
          <Notice kind="error">{t("therapist.overdue_n", { count: queue.data.overdue_count, minutes: target })}</Notice>
        </div>
      )}
      <div className="mb-5 inline-flex rounded-xl bg-stone-200/70 p-1" role="tablist">
        {["open", "reviewed", "closed"].map((s) => (
          <button key={s} role="tab" aria-selected={status === s} className={tab(s)} onClick={() => setStatus(s)}>{t(`status.${s}`)}</button>
        ))}
      </div>
      <Async state={state}>
        {(flags) => flags.length === 0 ? <p className="text-stone-500">{t("therapist.empty")}</p> : (
          <ul className="space-y-3">
            {flags.map((f) => {
              const waited = (now - new Date(f.created_at).getTime()) / 60000;
              const overdue = f.status === "open" && waited > target;
              return (
                <li key={f.id}>
                  <Link to={`/therapist/flags/${f.id}`}
                    className={`card block p-4 transition hover:border-brand-500 ${overdue ? "border-red-300 bg-red-50/40" : ""}`}>
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <StatusChip status={f.status} />
                      {overdue && <span className="rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold text-white">{t("therapist.overdue")}</span>}
                      <span className="font-semibold" dir="ltr">{f.user_alias}</span>
                      <span className="text-stone-500">· {t("therapist.source")}: {t(`source.${f.source}`)}</span>
                      <span className="ms-auto text-xs text-stone-500">
                        {f.status === "open" ? t("therapist.waiting", { time: formatWaiting(waited) }) : formatDateTime(f.created_at)}
                      </span>
                    </div>
                    <p className="mt-2 line-clamp-2 text-stone-700" dir="auto">“{f.trigger_excerpt}”</p>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </Async>
    </div>
  );
}
