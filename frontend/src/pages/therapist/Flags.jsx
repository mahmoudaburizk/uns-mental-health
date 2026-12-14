import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { Async, PageTitle, StatusChip, useApi } from "../../components/ui";
import { formatDateTime } from "../../i18n";

export default function Flags() {
  const { t } = useTranslation();
  const [status, setStatus] = useState("open");
  const state = useApi(`/therapist/flags?status=${status}`);
  const tab = (s) => `rounded-lg px-4 py-2 text-sm font-semibold ${status === s ? "bg-white shadow-sm text-brand-800" : "text-stone-600"}`;

  return (
    <div>
      <PageTitle>{t("therapist.title")}</PageTitle>
      <div className="mb-5 inline-flex rounded-xl bg-stone-200/70 p-1" role="tablist">
        {["open", "reviewed", "closed"].map((s) => (
          <button key={s} role="tab" aria-selected={status === s} className={tab(s)} onClick={() => setStatus(s)}>{t(`status.${s}`)}</button>
        ))}
      </div>
      <Async state={state}>
        {(flags) => flags.length === 0 ? <p className="text-stone-500">{t("therapist.empty")}</p> : (
          <ul className="space-y-3">
            {flags.map((f) => (
              <li key={f.id}>
                <Link to={`/therapist/flags/${f.id}`} className="card block p-4 transition hover:border-brand-500">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <StatusChip status={f.status} />
                    <span className="font-semibold" dir="ltr">{f.user_alias}</span>
                    <span className="text-stone-500">· {t("therapist.source")}: {t(`source.${f.source}`)}</span>
                    <span className="ms-auto text-xs text-stone-500">{formatDateTime(f.created_at)}</span>
                  </div>
                  <p className="mt-2 line-clamp-2 text-stone-700" dir="auto">“{f.trigger_excerpt}”</p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Async>
    </div>
  );
}
