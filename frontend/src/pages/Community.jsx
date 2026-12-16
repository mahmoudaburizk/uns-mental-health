import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import ReportButton from "../components/ReportButton";
import { ErrorBox, Loading, PageTitle } from "../components/ui";
import { formatDateTime } from "../i18n";

// Shows the anonymous alias of a post/comment author (real names are never shown).
export function Author({ name, mine }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-2 text-sm font-semibold text-stone-700">
      <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-brand-800" aria-hidden>👤</span>
      <span dir="ltr">{name}</span>
      {mine && <span className="chip bg-stone-200 text-stone-700">{t("community.you")}</span>}
    </span>
  );
}

const PAGE_SIZE = 20;

// Community screen: anonymous posts, 20 per page, with a "load more" button.
export default function Community() {
  const { t } = useTranslation();
  const [posts, setPosts] = useState([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [text, setText] = useState("");
  const [posting, setPosting] = useState(false);

  useEffect(() => {
    setLoading(true);
    api(`/posts?page=${page}`)
      .then((items) => {
        setPosts((p) => (page === 1 ? items : [...p, ...items]));
        setHasMore(items.length === PAGE_SIZE);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [page]);

  // Publish a new anonymous post and put it at the top of the list.
  async function submit(e) {
    e.preventDefault();
    if (!text.trim()) return;
    setPosting(true);
    try {
      const post = await api("/posts", { method: "POST", body: { content: text } });
      setPosts((p) => [post, ...p]);
      setText("");
    } finally {
      setPosting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageTitle>{t("community.title")}</PageTitle>
      <p className="-mt-4 mb-5 text-sm text-stone-600">🔒 {t("community.intro")}</p>

      <form onSubmit={submit} className="card mb-6 space-y-3">
        <textarea rows={3} maxLength={5000} dir="auto" className="input" placeholder={t("community.new_placeholder")}
          value={text} onChange={(e) => setText(e.target.value)} />
        <div className="flex justify-end">
          <button className="btn-primary" disabled={posting || !text.trim()}>{t("community.post")}</button>
        </div>
      </form>

      {error && <ErrorBox error={error} />}
      {!loading && posts.length === 0 && !error && <p className="text-center text-stone-500">{t("community.empty")}</p>}
      <ul className="space-y-4">
        {posts.map((p) => (
          <li key={p.id} className="card">
            <div className="flex items-center justify-between gap-2">
              <Author name={p.author} mine={p.is_mine} />
              <span className="text-xs text-stone-500">{formatDateTime(p.created_at)}</span>
            </div>
            <p className="mt-3 whitespace-pre-wrap leading-relaxed" dir="auto">{p.content}</p>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-100 pt-3">
              <Link to={`/community/${p.id}`} className="text-sm font-semibold text-brand-700">
                💬 {t("community.comments", { count: p.comment_count })}
              </Link>
              {!p.is_mine && <ReportButton target={{ post_id: p.id }} />}
            </div>
          </li>
        ))}
      </ul>
      {loading && <Loading />}
      {!loading && hasMore && posts.length > 0 && (
        <div className="mt-6 text-center">
          <button className="btn-ghost" onClick={() => setPage(page + 1)}>{t("community.load_more")}</button>
        </div>
      )}
    </div>
  );
}
