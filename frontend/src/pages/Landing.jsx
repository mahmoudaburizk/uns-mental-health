import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { LanguageSwitcher, Logo } from "../components/Layout";
import { EMOTION_STYLE } from "../components/ui";

const FEATURES = [
  ["💬", "f_chat"], ["🧘", "f_ex"], ["📈", "f_progress"], ["🤝", "f_comm"],
];
const STEPS = ["step1", "step2", "step3"];
const SAFETY = [["🛟", "s_detect"], ["🩺", "s_review"], ["📞", "s_hotline"]];

/** A static example of a chat exchange, so visitors see what Uns feels like before signing up. */
function ChatPreview() {
  const { t } = useTranslation();
  return (
    <div className="card mx-auto w-full max-w-md p-4 shadow-lg" aria-label={t("landing.preview_label")}>
      <div className="flex items-center gap-2 border-b border-stone-100 pb-3">
        <img src="/favicon.svg" alt="" className="h-8 w-8" />
        <div className="text-start">
          <p className="text-sm font-bold text-stone-900">{t("app.name")}</p>
          <p className="text-xs text-emerald-600">● {t("landing.preview_online")}</p>
        </div>
      </div>
      <div className="space-y-3 py-4 text-sm">
        <div className="flex flex-col items-end">
          <p className="max-w-[85%] rounded-2xl rounded-ee-sm bg-brand-700 px-3 py-2 text-start text-white">
            {t("landing.preview_user")}
          </p>
          <span className={`chip mt-1 ${EMOTION_STYLE.anxiety}`}>{t("emotions.anxiety")}</span>
        </div>
        <p className="max-w-[85%] rounded-2xl rounded-es-sm bg-stone-100 px-3 py-2 text-start text-stone-800">
          {t("landing.preview_bot")}
        </p>
        <div className="flex max-w-[85%] items-center gap-2 rounded-xl border border-brand-200 bg-brand-50 px-3 py-2 text-start">
          <span aria-hidden>🧘</span>
          <div>
            <p className="text-xs text-brand-800">{t("landing.preview_ex_label")}</p>
            <p className="font-semibold text-stone-900">{t("landing.preview_ex")}</p>
          </div>
        </div>
      </div>
      <p className="border-t border-stone-100 pt-2 text-center text-xs text-stone-400">{t("landing.preview_note")}</p>
    </div>
  );
}

export default function Landing() {
  const { t } = useTranslation();
  return (
    <div className="min-h-full bg-gradient-to-b from-brand-50 via-stone-50 to-stone-50">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:py-4">
        <Logo />
        <div className="flex gap-2">
          <LanguageSwitcher />
          <Link to="/login" className="btn-ghost">{t("nav.login")}</Link>
        </div>
      </header>

      {/* Hero: message on one side, a chat example on the other */}
      <section className="mx-auto grid max-w-6xl items-center gap-8 px-4 pt-4 pb-10 sm:pt-10 sm:pb-16 lg:grid-cols-2 lg:pt-16">
        <div className="text-center lg:text-start">
          <span className="chip bg-brand-100 text-brand-800">{t("landing.badge")}</span>
          <h1 className="mt-3 text-[1.75rem] font-extrabold leading-snug text-stone-900 sm:text-4xl md:text-5xl">{t("landing.title")}</h1>
          <p className="mx-auto mt-3 max-w-xl text-base text-stone-600 sm:mt-5 sm:text-lg lg:mx-0">{t("landing.subtitle")}</p>
          <div className="mt-6 flex flex-wrap justify-center gap-3 sm:mt-8 lg:justify-start">
            <Link to="/register" className="btn-primary px-5 py-2.5 text-base sm:px-6 sm:py-3">{t("landing.cta_start")}</Link>
            <Link to="/login" className="btn-ghost px-5 py-2.5 text-base sm:px-6 sm:py-3">{t("landing.cta_login")}</Link>
          </div>
          <ul className="mt-6 flex flex-wrap justify-center gap-x-5 gap-y-2 text-sm text-stone-600 lg:justify-start">
            {["point_free", "point_lang", "point_anon"].map((k) => (
              <li key={k} className="flex items-center gap-1.5"><span className="text-brand-600" aria-hidden>✓</span>{t(`landing.${k}`)}</li>
            ))}
          </ul>
        </div>
        <ChatPreview />
      </section>

      {/* Features */}
      <section className="mx-auto max-w-6xl px-4 pb-16">
        <h2 className="text-center text-2xl font-bold text-stone-900 md:text-3xl">{t("landing.features_title")}</h2>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(([icon, key]) => (
            <div key={key} className="card transition hover:-translate-y-0.5 hover:shadow-md">
              <div className="grid h-12 w-12 place-items-center rounded-xl bg-brand-50 text-2xl" aria-hidden>{icon}</div>
              <h3 className="mt-3 font-bold text-stone-900">{t(`landing.${key}`)}</h3>
              <p className="mt-1 text-sm text-stone-600">{t(`landing.${key}_d`)}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section className="border-y border-stone-200 bg-white py-10 sm:py-16">
        <div className="mx-auto max-w-5xl px-4">
          <h2 className="text-center text-2xl font-bold text-stone-900 md:text-3xl">{t("landing.how_title")}</h2>
          <ol className="mt-10 grid gap-8 md:grid-cols-3">
            {STEPS.map((key, i) => (
              <li key={key} className="text-center">
                <span className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-brand-700 text-lg font-bold text-white">{i + 1}</span>
                <h3 className="mt-4 font-bold text-stone-900">{t(`landing.${key}`)}</h3>
                <p className="mx-auto mt-1 max-w-xs text-sm text-stone-600">{t(`landing.${key}_d`)}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Safety */}
      <section className="mx-auto max-w-6xl px-4 py-10 sm:py-16">
        <div className="text-center">
          <h2 className="text-2xl font-bold text-stone-900 md:text-3xl">{t("landing.safety_title")}</h2>
          <p className="mx-auto mt-3 max-w-2xl text-stone-600">{t("landing.safety_sub")}</p>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {SAFETY.map(([icon, key]) => (
            <div key={key} className="card flex gap-4">
              <div className="text-3xl" aria-hidden>{icon}</div>
              <div>
                <h3 className="font-bold text-stone-900">{t(`landing.${key}`)}</h3>
                <p className="mt-1 text-sm text-stone-600">{t(`landing.${key}_d`)}</p>
              </div>
            </div>
          ))}
        </div>
        <p className="mx-auto mt-6 max-w-3xl rounded-2xl bg-white/70 p-4 text-center text-sm text-stone-600">🔒 {t("landing.privacy")}</p>
      </section>

      {/* Closing call to action */}
      <section className="px-4 pb-16">
        <div className="mx-auto max-w-4xl rounded-3xl bg-brand-800 px-5 py-8 sm:px-6 sm:py-12 text-center text-white">
          <h2 className="text-2xl font-bold md:text-3xl">{t("landing.final_title")}</h2>
          <p className="mx-auto mt-3 max-w-xl text-brand-100">{t("landing.final_sub")}</p>
          <Link to="/register" className="btn mt-6 bg-white px-6 py-3 text-base text-brand-800 hover:bg-brand-50">
            {t("landing.cta_start")}
          </Link>
        </div>
      </section>

      <footer className="border-t border-stone-200 px-4 py-6 text-center text-xs text-stone-500">
        <p className="mx-auto max-w-3xl">{t("disclaimer")}</p>
        <p className="mt-2">© {new Date().getFullYear()} {t("app.name")}</p>
      </footer>
    </div>
  );
}
