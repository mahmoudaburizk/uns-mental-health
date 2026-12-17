import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import ReportButton from "../components/ReportButton";
import { Async, useApi } from "../components/ui";
import { formatDateTime } from "../i18n";
import { Author } from "./Community";

// One community post with its comments and a form to reply.
export default function PostDetail() {
  const { t } = useTranslation();
  const { id } = useParams();
  const state = useApi(`/posts/${id}`);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  // Add a comment and update the list without reloading.
  async function comment(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const c = await api(`/posts/${id}/comments`, { method: "POST", body: { content: text } });
      state.setData((p) => ({ ...p, comments: [...p.comments, c], comment_count: p.comment_count + 1 }));
      setText("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Link to="/community" className="text-sm font-semibold text-brand-700">← {t("community.back")}</Link>
      <Async state={state}>
        {(p) => (
          <>
            <article className="card mt-4">
              <div className="flex items-center justify-between gap-2">
                <Author name={p.author} mine={p.is_mine} />
                <span className="text-xs text-stone-500">{formatDateTime(p.created_at)}</span>
              </div>
              <p className="mt-3 whitespace-pre-wrap leading-relaxed" dir="auto">{p.content}</p>
              {!p.is_mine && <div className="mt-3 border-t border-stone-100 pt-3"><ReportButton target={{ post_id: p.id }} /></div>}
            </article>

            <h2 className="mt-6 mb-3 font-semibold text-stone-700">{t("community.comments", { count: p.comment_count })}</h2>
            {p.comments.length === 0 && <p className="text-sm text-stone-500">{t("community.no_comments")}</p>}
            <ul className="space-y-3">
              {p.comments.map((c) => (
                <li key={c.id} className="card p-4">
                  <div className="flex items-center justify-between gap-2">
                    <Author name={c.author} mine={c.is_mine} />
                    <span className="text-xs text-stone-500">{formatDateTime(c.created_at)}</span>
                  </div>
                  <p className="mt-2 whitespace-pre-wrap" dir="auto">{c.content}</p>
                  {!c.is_mine && <div className="mt-2"><ReportButton target={{ comment_id: c.id }} /></div>}
                </li>
              ))}
            </ul>

            <form onSubmit={comment} className="card mt-4 space-y-3">
              <textarea rows={2} maxLength={2000} dir="auto" className="input" placeholder={t("community.comment_placeholder")}
                value={text} onChange={(e) => setText(e.target.value)} />
              <div className="flex justify-end">
                <button className="btn-primary" disabled={busy || !text.trim()}>{t("community.reply")}</button>
              </div>
            </form>
          </>
        )}
      </Async>
    </div>
  );
}
