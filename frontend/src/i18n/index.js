import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import ar from "./ar.json";
import en from "./en.json";

const LANG_KEY = "uns_lang";

export function applyDirection(lng) {
  document.documentElement.lang = lng;
  document.documentElement.dir = lng === "ar" ? "rtl" : "ltr";
}

export function setLanguage(lng) {
  localStorage.setItem(LANG_KEY, lng);
  i18n.changeLanguage(lng);
}

const initial = localStorage.getItem(LANG_KEY) || "ar";

i18n.use(initReactI18next).init({
  resources: { ar: { translation: ar }, en: { translation: en } },
  lng: initial,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

applyDirection(initial);
i18n.on("languageChanged", applyDirection);

export const locale = () => (i18n.language === "ar" ? "ar-EG" : "en-GB");
export const formatDate = (iso, opts = { dateStyle: "medium" }) =>
  new Intl.DateTimeFormat(locale(), opts).format(new Date(iso));
export const formatDateTime = (iso) =>
  new Intl.DateTimeFormat(locale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));

/** "25 min" / "3 hr" for how long something has been waiting. */
export function formatWaiting(minutes) {
  const [value, unit] = minutes < 60 ? [Math.max(1, Math.round(minutes)), "minute"]
    : minutes < 48 * 60 ? [Math.floor(minutes / 60), "hour"] : [Math.floor(minutes / 1440), "day"];
  return new Intl.NumberFormat(locale(), { style: "unit", unit, unitDisplay: "short" }).format(value);
}

export default i18n;
