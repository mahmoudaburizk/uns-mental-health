import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { MOOD_EMOJI, todayISO, useApi } from "../components/ui";
import { useAuth } from "../context/AuthContext";

// Shortcut cards on the home screen: [route, icon, translation key].
const CARDS = [
  ["/chat", "💬", "chat"], ["/exercises", "🧘", "exercises"],
  ["/progress", "📈", "progress"], ["/community", "🤝", "community"],
];

// Home screen: greeting, today's mood, therapist replies and shortcuts.
export default function Dashboard() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const mood = useApi("/mood?days=1");
  const flags = useApi("/users/me/flags");
  const today = mood.data?.find((m) => m.entry_date === todayISO());
  const replies = (flags.data || []).filter((f) => f.therapist_reply);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-stone-900">{t("dashboard.hello", { name: user.display_name })}</h1>

      {replies.length > 0 && (
        <Link to="/account" className="card flex items-center justify-between border-brand-300 bg-brand-50">
          <span className="font-semibold text-brand-900">💌 {t("dashboard.replies_title")}</span>
          <span className="btn-ghost">{t("dashboard.view")}</span>
        </Link>
      )}

      <div className="card flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-lg font-semibold">{t("dashboard.how_today")}</p>
          {today && <p className="mt-1 text-stone-600">{t("dashboard.mood_logged", { emoji: MOOD_EMOJI[today.score] })}</p>}
        </div>
        <Link to="/mood" className={today ? "btn-ghost" : "btn-primary"}>
          {today ? t("dashboard.change") : t("dashboard.log_mood")}
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {CARDS.map(([to, icon, key]) => (
          <Link key={key} to={to} className="card flex items-center gap-4 transition hover:border-brand-500 hover:shadow">
            <span className="text-3xl" aria-hidden>{icon}</span>
            <span>
              <span className="block font-bold text-stone-900">{t(`nav.${key}`)}</span>
              <span className="text-sm text-stone-600">{t(`dashboard.${key}_d`)}</span>
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
