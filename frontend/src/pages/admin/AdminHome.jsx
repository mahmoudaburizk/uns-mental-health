import { useTranslation } from "react-i18next";
import { Async, PageTitle, useApi } from "../../components/ui";

// Admin home: numbers about the system (users, chats, open flags, reports...).
export default function AdminHome() {
  const { t } = useTranslation();
  const state = useApi("/admin/stats");
  return (
    <div className="space-y-6">
      <PageTitle action={<a href="/admin" className="btn-primary">{t("admin.open_panel")} ↗</a>}>
        {t("admin.title")}
      </PageTitle>
      <p className="text-stone-600">{t("admin.panel_d")}</p>
      <Async state={state}>
        {(s) => {
          const tiles = [
            ["users", s.users_by_role.user], ["therapists", s.users_by_role.therapist],
            ["admins", s.users_by_role.admin], ["active", s.active_users],
            ["sessions", s.chat_sessions], ["messages", s.messages],
            ["open_flags", s.open_flags], ["pending_reports", s.pending_reports],
            ["posts", s.posts], ["comments", s.comments], ["moods", s.mood_entries],
          ];
          return (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {tiles.map(([k, v]) => (
                <div key={k} className={`card p-4 ${(k === "open_flags" || k === "pending_reports") && v > 0 ? "border-amber-300 bg-amber-50" : ""}`}>
                  <p className="text-sm text-stone-500">{t(`admin.${k}`)}</p>
                  <p className="mt-1 text-2xl font-extrabold">{v}</p>
                </div>
              ))}
            </div>
          );
        }}
      </Async>
    </div>
  );
}
