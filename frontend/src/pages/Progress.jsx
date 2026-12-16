import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Async, MOOD_EMOJI, PageTitle, useApi } from "../components/ui";
import { formatDate } from "../i18n";

// One series per chart, so one validated mark color (passes lightness, chroma and 3:1 contrast on white).
const MARK = "#0d9488";
const GRID = "#e7e5e4";
const AXIS = { fontSize: 12, fill: "#57534e" };
const EMOTIONS = ["sadness", "anxiety", "anger", "stress", "joy", "neutral"];

function Tile({ label, value, sub }) {
  return (
    <div className="card p-4">
      <p className="text-sm text-stone-500">{label}</p>
      <p className="mt-1 text-2xl font-extrabold text-stone-900">{value}</p>
      {sub && <p className="text-xs text-stone-500">{sub}</p>}
    </div>
  );
}

function ChartCard({ title, children, table }) {
  const { t } = useTranslation();
  return (
    <section className="card">
      <h2 className="mb-4 font-bold text-stone-800">{title}</h2>
      <div className="h-64" dir="ltr">{children}</div>
      <details className="mt-3 text-sm text-stone-600">
        <summary className="cursor-pointer select-none">{t("progress.table")}</summary>
        {table}
      </details>
    </section>
  );
}

function ChartTooltip({ active, payload, label, format }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-stone-200 bg-white px-3 py-2 text-sm shadow">
      {format(label, payload[0].value)}
    </div>
  );
}

// Progress screen: mood chart and exercise statistics over time.
export default function Progress() {
  const { t, i18n } = useTranslation();
  const [days, setDays] = useState(30);
  const progress = useApi(`/progress?days=${days}`);
  const mood = useApi(`/mood?days=${days}`);
  const rtl = i18n.dir() === "rtl";

  const moodData = (mood.data || []).map((m) => ({
    date: m.entry_date, label: formatDate(m.entry_date + "T12:00:00", { day: "numeric", month: "short" }), score: m.score,
  }));

  return (
    <div className="space-y-6">
      <PageTitle action={
        <select className="input w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label={t("progress.title")}>
          {[7, 30, 90].map((n) => <option key={n} value={n}>{t("progress.days", { n })}</option>)}
        </select>
      }>
        {t("progress.title")}
      </PageTitle>

      <Async state={progress}>
        {(p) => {
          const emotionData = EMOTIONS.map((e) => ({ key: e, label: t(`emotions.${e}`), count: p.emotion_counts[e] || 0 }));
          const hasEmotions = emotionData.some((d) => d.count > 0);
          return (
            <>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <Tile label={t("progress.mood_avg")}
                  value={p.mood_average != null ? `${p.mood_average} / 5` : "—"}
                  sub={p.mood_average != null ? MOOD_EMOJI[Math.round(p.mood_average)] : null} />
                <Tile label={t("progress.streak")} value={t("progress.streak_v", { count: p.mood_streak_days })} />
                <Tile label={t("progress.exercises_done")} value={p.exercises_completed} />
                <Tile label={t("progress.completion")}
                  value={p.completion_rate != null ? `${Math.round(p.completion_rate * 100)}%` : "—"} />
              </div>

              {moodData.length === 0 && !hasEmotions && (
                <p className="card text-stone-600">{t("progress.no_data")}</p>
              )}

              <div className="grid gap-6 lg:grid-cols-2">
                {moodData.length > 0 && (
                  <ChartCard title={t("progress.mood_trend")} table={
                    <table className="mt-2 w-full text-start">
                      <tbody>{moodData.map((d) => (
                        <tr key={d.date} className="border-b border-stone-100"><td className="py-1">{d.label}</td><td>{d.score} {MOOD_EMOJI[d.score]}</td></tr>
                      ))}</tbody>
                    </table>
                  }>
                    <ResponsiveContainer>
                      <LineChart data={moodData} margin={{ top: 8, right: 12, bottom: 0, left: 12 }}>
                        <CartesianGrid stroke={GRID} vertical={false} />
                        <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} reversed={rtl} minTickGap={16} />
                        <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} tick={AXIS} tickLine={false} axisLine={false}
                          width={28} orientation={rtl ? "right" : "left"} />
                        <Tooltip cursor={{ stroke: "#a8a29e", strokeDasharray: "3 3" }}
                          content={<ChartTooltip format={(l, v) => `${l}: ${MOOD_EMOJI[v]} ${t(`mood.s${v}`)}`} />} />
                        <Line type="monotone" dataKey="score" stroke={MARK} strokeWidth={2}
                          dot={{ r: 4, fill: MARK, stroke: "#fff", strokeWidth: 2 }} activeDot={{ r: 6 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </ChartCard>
                )}

                {hasEmotions && (
                  <ChartCard title={t("progress.emotions")} table={
                    <table className="mt-2 w-full text-start">
                      <tbody>{emotionData.map((d) => (
                        <tr key={d.key} className="border-b border-stone-100"><td className="py-1">{d.label}</td><td>{d.count}</td></tr>
                      ))}</tbody>
                    </table>
                  }>
                    <ResponsiveContainer>
                      <BarChart data={emotionData} margin={{ top: 8, right: 12, bottom: 0, left: 12 }}>
                        <CartesianGrid stroke={GRID} vertical={false} />
                        <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} reversed={rtl} interval={0} />
                        <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} width={28}
                          orientation={rtl ? "right" : "left"} />
                        <Tooltip cursor={{ fill: "#f5f5f4" }} content={<ChartTooltip format={(l, v) => `${l}: ${v}`} />} />
                        <Bar dataKey="count" fill={MARK} radius={[4, 4, 0, 0]} maxBarSize={40} />
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartCard>
                )}
              </div>
            </>
          );
        }}
      </Async>
    </div>
  );
}
