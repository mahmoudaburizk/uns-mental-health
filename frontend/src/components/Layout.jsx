import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useFlagQueue } from "./useFlagQueue";

const LINKS = {
  user: ["dashboard", "chat", "exercises", "mood", "progress", "community", "account"],
  therapist: ["therapist"],
  admin: ["admin"],
};
const PATHS = { therapist: "/therapist", admin: "/admin-home" };

export function LanguageSwitcher({ className = "" }) {
  const { t, i18n } = useTranslation();
  const { changeLanguage } = useAuth();
  return (
    <button
      className={`btn-ghost px-3 ${className}`}
      onClick={() => changeLanguage(i18n.language === "ar" ? "en" : "ar")}
      lang={i18n.language === "ar" ? "en" : "ar"}
    >
      {t("lang.switch")}
    </button>
  );
}

export function Logo() {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-2 text-xl font-extrabold text-brand-800">
      <img src="/favicon.svg" alt="" className="h-8 w-8" />
      {t("app.name")}
    </span>
  );
}

export default function Layout() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const links = LINKS[user?.role] || [];
  const queue = useFlagQueue(user?.role === "therapist");
  const badge = (k) =>
    k === "therapist" && queue?.open_count ? (
      <span className={`ms-2 rounded-full px-2 py-0.5 text-xs font-bold text-white ${queue.overdue_count ? "bg-red-600" : "bg-amber-500"}`}>
        {queue.open_count}
      </span>
    ) : null;

  const linkClass = ({ isActive }) =>
    `rounded-lg px-3 py-2 text-sm font-semibold transition ${
      isActive ? "bg-brand-100 text-brand-800" : "text-stone-600 hover:bg-stone-100"
    }`;

  return (
    <div className="flex min-h-full flex-col">
      <header className="sticky top-[env(safe-area-inset-top,0px)] z-20 border-b border-stone-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
          <Link to="/"><Logo /></Link>
          <nav className="hidden flex-1 items-center gap-1 lg:flex">
            {links.map((k) => (
              <NavLink key={k} to={PATHS[k] || `/${k}`} className={linkClass}>{t(`nav.${k}`)}{badge(k)}</NavLink>
            ))}
          </nav>
          <div className="ms-auto flex items-center gap-2">
            <LanguageSwitcher />
            <button className="btn-ghost hidden lg:inline-flex" onClick={() => { logout(); navigate("/"); }}>
              {t("nav.logout")}
            </button>
            <button className="btn-ghost lg:hidden" onClick={() => setOpen(!open)} aria-expanded={open}>
              ☰ <span className="sr-only">{t("nav.menu")}</span>
              {queue?.open_count ? <span className="ms-1 inline-block h-2.5 w-2.5 rounded-full bg-red-600" aria-hidden="true" /> : null}
            </button>
          </div>
        </div>
        {open && (
          <nav className="flex flex-col gap-1 border-t border-stone-200 px-4 py-3 lg:hidden" onClick={() => setOpen(false)}>
            {links.map((k) => (
              <NavLink key={k} to={PATHS[k] || `/${k}`} className={linkClass}>{t(`nav.${k}`)}{badge(k)}</NavLink>
            ))}
            <button className="rounded-lg px-3 py-2 text-start text-sm font-semibold text-red-700 hover:bg-red-50"
              onClick={() => { logout(); navigate("/"); }}>
              {t("nav.logout")}
            </button>
          </nav>
        )}
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Outlet />
      </main>

      {/* The chat shows the disclaimer under its input box, so the footer would repeat it. */}
      {!pathname.startsWith("/chat") && (
        <footer className="border-t border-stone-200 bg-white px-4 py-4 text-center text-xs text-stone-500">
          {t("disclaimer")}
        </footer>
      )}
    </div>
  );
}
