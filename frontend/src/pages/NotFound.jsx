import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { homeFor, useAuth } from "../context/AuthContext";

// Shown when the address does not match any screen.
export default function NotFound() {
  const { t } = useTranslation();
  const { user } = useAuth();
  return (
    <div className="py-20 text-center">
      <p className="text-5xl" aria-hidden>🧭</p>
      <h1 className="mt-4 text-2xl font-bold">{t("common.not_found")}</h1>
      <Link to={user ? homeFor(user.role) : "/"} className="btn-primary mt-6">{t("common.home")}</Link>
    </div>
  );
}
