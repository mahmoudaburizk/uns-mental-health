import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import {
  CrisisBanner, EmotionChip, ErrorBox, ExerciseCard, Loading, Notice, errorText, useApi,
} from "../components/ui";
import { formatDate } from "../i18n";

// One chat message bubble; the user's messages also show the detected emotion.
function Bubble({ msg }) {
  const mine = msg.sender === "user";
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[85%] md:max-w-[70%] ${mine ? "items-end" : "items-start"} flex flex-col gap-1`}>
        <div
          dir="auto"
          className={`whitespace-pre-wrap rounded-2xl px-4 py-2.5 leading-relaxed ${
            mine ? "rounded-ee-sm bg-brand-700 text-white" : "rounded-es-sm border border-stone-200 bg-white text-stone-800"
          } ${msg.pending ? "opacity-60" : ""}`}
        >
          {msg.content}
        </div>
        {mine && msg.emotion && <EmotionChip emotion={msg.emotion} />}
      </div>
    </div>
  );
}

// Chat screen: list of past sessions + the conversation with the AI assistant (Gemini on the server).
export default function Chat() {
  const { t } = useTranslation();
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const sessions = useApi("/sessions");
  const [messages, setMessages] = useState([]);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [extras, setExtras] = useState({}); // bot message id -> { exercises, crisis }
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState("");
  const skipLoad = useRef(null);
  const bottom = useRef(null);

  // Load the messages whenever the user opens another session.
  useEffect(() => {
    if (!sessionId) { setMessages([]); return; }
    if (skipLoad.current === sessionId) { skipLoad.current = null; return; }
    setLoadingMsgs(true);
    setLoadError(null);
    api(`/sessions/${sessionId}/messages`)
      .then(setMessages)
      .catch(setLoadError)
      .finally(() => setLoadingMsgs(false));
  }, [sessionId]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, sending]);

  // Start a new empty chat session.
  async function newSession() {
    const s = await api("/sessions", { method: "POST", body: {} });
    sessions.setData((list) => [s, ...(list || [])]);
    navigate(`/chat/${s.id}`);
  }

  // Send a message: show it at once, then add the server's reply, suggested exercises and any crisis notice.
  async function send(e) {
    e?.preventDefault();
    const content = text.trim();
    if (!content || sending) return;
    setSending(true);
    setSendError("");
    setText("");
    setMessages((m) => [...m, { id: "pending", sender: "user", content, pending: true }]);
    try {
      let id = sessionId;
      if (!id) {
        const s = await api("/sessions", { method: "POST", body: {} });
        id = String(s.id);
        skipLoad.current = id; // we already show the messages locally
        navigate(`/chat/${id}`, { replace: true });
      }
      const res = await api(`/sessions/${id}/messages`, { method: "POST", body: { content } });
      setMessages((m) => [...m.filter((x) => x.id !== "pending"), res.user_message, res.bot_message]);
      setExtras((x) => ({ ...x, [res.bot_message.id]: { exercises: res.exercises, crisis: res.crisis_notice } }));
      sessions.reload();
    } catch (err) {
      setMessages((m) => m.filter((x) => x.id !== "pending"));
      setText(content);
      setSendError(err.status === 0 ? errorText(t, err) : err.status === 429 ? t("common.too_many") : t("chat.error_send"));
    } finally {
      setSending(false);
    }
  }

  const list = (
    <aside className={`${sessionId ? "hidden lg:flex" : "flex"} w-full flex-col gap-2 lg:w-64 lg:shrink-0`}>
      <button className="btn-primary" onClick={newSession}>＋ {t("chat.new")}</button>
      <h2 className="mt-2 px-1 text-xs font-bold uppercase tracking-wide text-stone-500">{t("chat.sessions")}</h2>
      <div className="flex flex-col gap-1 overflow-y-auto">
        {sessions.loading && !sessions.data && <Loading />}
        {sessions.data?.length === 0 && <p className="px-1 text-sm text-stone-500">{t("chat.no_sessions")}</p>}
        {sessions.data?.map((s) => (
          <Link key={s.id} to={`/chat/${s.id}`}
            className={`rounded-xl px-3 py-2 text-sm transition ${String(s.id) === sessionId ? "bg-brand-100 text-brand-900" : "hover:bg-stone-100"}`}>
            <span className="block truncate font-semibold" dir="auto">{s.title || t("chat.untitled")}</span>
            <span className="text-xs text-stone-500">{formatDate(s.started_at)}</span>
          </Link>
        ))}
      </div>
    </aside>
  );

  return (
    <div className="flex gap-6">
      {list}
      <section className={`${sessionId ? "flex" : "hidden lg:flex"} h-[calc(100vh-11rem)] min-h-[28rem] flex-1 flex-col rounded-2xl border border-stone-200 bg-stone-100/60`}>
        <div className="flex items-center gap-2 border-b border-stone-200 px-4 py-2 lg:hidden">
          <Link to="/chat" className="text-sm font-semibold text-brand-700">← {t("chat.back")}</Link>
        </div>
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {loadingMsgs && <Loading />}
          {loadError && <ErrorBox error={loadError} />}
          {!loadingMsgs && messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center text-stone-600">
              <p className="text-4xl" aria-hidden>🌿</p>
              <p className="mt-3 text-lg font-bold text-stone-800">{t("chat.empty_title")}</p>
              <p className="mt-1 text-sm">{t("chat.empty_d")}</p>
            </div>
          )}
          {messages.map((m) => (
            <div key={m.id} className="space-y-3">
              <Bubble msg={m} />
              {extras[m.id]?.crisis && <CrisisBanner notice={extras[m.id].crisis} />}
              {extras[m.id]?.exercises?.length > 0 && (
                <div>
                  <p className="mb-2 text-sm font-semibold text-stone-600">{t("chat.suggested")}</p>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {extras[m.id].exercises.map((ex) => (
                      <ExerciseCard key={ex.user_exercise_id} exercise={ex}
                        to={`/exercises/${ex.exercise_id}?ue=${ex.user_exercise_id}`} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
          {sending && <p className="animate-pulse text-sm text-stone-500">{t("chat.typing")}</p>}
          <div ref={bottom} />
        </div>
        <form onSubmit={send} className="border-t border-stone-200 bg-white p-3">
          {sendError && <div className="mb-2"><Notice kind="error">{sendError}</Notice></div>}
          <div className="flex items-end gap-2">
            <textarea
              rows={1} dir="auto" maxLength={4000} value={text} placeholder={t("chat.placeholder")}
              className="input max-h-40 min-h-[2.75rem] resize-none"
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) send(e); }}
            />
            <button className="btn-primary h-11" disabled={sending || !text.trim()}>{t("chat.send")}</button>
          </div>
          <p className="mt-2 text-center text-[11px] text-stone-500">{t("disclaimer")}</p>
        </form>
      </section>
    </div>
  );
}
