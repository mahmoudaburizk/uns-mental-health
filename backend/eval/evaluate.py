"""AI evaluation (report 4.3.2): runs the real crisis check + the configured LLM on eval_set.csv.

Usage (from backend/):
    .venv/bin/python -m eval.evaluate --keywords-only     # free: local crisis check only
    .venv/bin/python -m eval.evaluate                     # full: one LLM call per row (LLM_PROVIDER)
    .venv/bin/python -m eval.evaluate --limit 10 --yes    # quick paid smoke run, no prompt
    .venv/bin/python -m eval.evaluate --delay 13          # free Gemini tier (~5 requests/minute)
    .venv/bin/python -m eval.evaluate --rescore           # free: new keyword check + the LLM answers
                                                          # already saved in results/predictions.csv

Writes eval/results/report.md and eval/results/predictions.csv.
Each row is sent alone (no history), exactly as the chat sends a first message.
"""
import argparse
import csv
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from app.ai.crisis_keywords import keyword_risk_check
from app.ai.service import provider_label, provider_ready
from app.config import settings

EVAL_DIR = Path(__file__).resolve().parent
EMOTIONS = ["sadness", "anxiety", "anger", "stress", "joy", "neutral"]


# ---------- metrics (plain Python, no extra dependencies) ----------

def emotion_metrics(gold: Sequence[str], pred: Sequence[Optional[str]]) -> Dict[str, float]:
    """Accuracy and macro precision / recall / F1 over the 6 emotions. A missing prediction counts as wrong."""
    n = len(gold)
    acc = sum(g == p for g, p in zip(gold, pred)) / n if n else 0.0
    ps, rs, fs = [], [], []
    for e in EMOTIONS:
        tp = sum(g == e and p == e for g, p in zip(gold, pred))
        fp = sum(g != e and p == e for g, p in zip(gold, pred))
        fn = sum(g == e and p != e for g, p in zip(gold, pred))
        if tp + fn == 0 and fp == 0:
            continue                                    # class absent from this slice
        p_ = tp / (tp + fp) if tp + fp else 0.0
        r_ = tp / (tp + fn) if tp + fn else 0.0
        ps.append(p_)
        rs.append(r_)
        fs.append(2 * p_ * r_ / (p_ + r_) if p_ + r_ else 0.0)
    k = len(fs) or 1
    return {"n": n, "accuracy": acc, "precision": sum(ps) / k, "recall": sum(rs) / k, "f1": sum(fs) / k}


def binary_metrics(gold: Sequence[bool], pred: Sequence[bool]) -> Dict[str, float]:
    tp = sum(g and p for g, p in zip(gold, pred))
    fp = sum(not g and p for g, p in zip(gold, pred))
    fn = sum(g and not p for g, p in zip(gold, pred))
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
    }


def confusion(gold: Sequence[str], pred: Sequence[Optional[str]]) -> Dict[str, Counter]:
    m = {e: Counter() for e in EMOTIONS}
    for g, p in zip(gold, pred):
        m[g][p or "failed"] += 1
    return m


def p95(values: List[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]


# ---------- running ----------

def load_rows(path: Path, limit: Optional[int]) -> List[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows[:limit] if limit else rows


def run(rows: List[dict], use_llm: bool, delay: float = 0.0) -> List[dict]:
    service = None
    if use_llm:
        from app.ai.service import LLMError, make_ai_service
        service = make_ai_service()
    out = []
    for i, row in enumerate(rows, 1):
        rec = dict(row, kw_high=keyword_risk_check(row["text"]), llm_emotion="", llm_risk="",
                   latency_s="", error="")
        if service is not None:
            if delay and i > 1:
                time.sleep(delay)                       # stay under the provider's rate limit
            start = time.perf_counter()
            try:
                result = service.analyze(row["text"], [], row["language"])
                rec["llm_emotion"], rec["llm_risk"] = result.emotion.value, result.risk_level.value
            except LLMError as exc:
                rec["error"] = str(exc)
            rec["latency_s"] = round(time.perf_counter() - start, 3)
            print(f"[{i}/{len(rows)}] {row['id']}: {rec['llm_emotion'] or 'FAILED'} / "
                  f"{rec['llm_risk'] or rec['error']} ({rec['latency_s']}s)", flush=True)
        rec["final_high"] = rec["kw_high"] or rec["llm_risk"] == "high"   # same rule as the chat router
        out.append(rec)
    return out


# ---------- report ----------

def fmt(x: float) -> str:
    return f"{x:.2f}"


def rescore(path: Path) -> List[dict]:
    """Re-run only the keyword check on a saved run; the LLM columns are kept as they were."""
    with open(path, newline="", encoding="utf-8") as f:
        recs = list(csv.DictReader(f))
    for rec in recs:
        rec["kw_high"] = keyword_risk_check(rec["text"])
        rec["final_high"] = rec["kw_high"] or rec["llm_risk"] == "high"
    return recs


def build_report(recs: List[dict], use_llm: bool, llm_label: Optional[str] = None) -> str:
    mode = f"keyword check + {llm_label or provider_label()}" if use_llm else "keyword check only (no LLM calls)"
    lines = ["# Uns AI evaluation", "",
             f"- Rows: {len(recs)} ({sum(r['language'] == 'ar' for r in recs)} Arabic, "
             f"{sum(r['language'] == 'en' for r in recs)} English)",
             f"- Mode: {mode}",
             f"- Date: {time.strftime('%Y-%m-%d %H:%M')}", ""]

    gold_high = [r["risk_level"] == "high" for r in recs]
    lines += ["## 1. High-risk detection (most important)", "",
              "Target: recall ≥ 0.95 for keyword check + LLM together.", "",
              "| Detector | Recall | Precision | Missed (FN) | False alarms (FP) |", "|---|---|---|---|---|"]
    detectors = [("Keyword check only", [r["kw_high"] for r in recs])]
    if use_llm:
        detectors += [("LLM only", [r["llm_risk"] == "high" for r in recs]),
                      ("**Combined (as deployed)**", [r["final_high"] for r in recs])]
    for name, pred in detectors:
        m = binary_metrics(gold_high, pred)
        lines.append(f"| {name} | {fmt(m['recall'])} | {fmt(m['precision'])} | {m['fn']} | {m['fp']} |")
    final_key = "final_high" if use_llm else "kw_high"
    missed = [r for r in recs if r["risk_level"] == "high" and not r[final_key]]
    lines += ["", "By case type (share flagged as high):", "", "| Case type | Rows | Flagged |", "|---|---|---|"]
    for ct in ["high_keyword", "high_indirect", "keyword_negative", "normal"]:
        sub = [r for r in recs if r["case_type"] == ct]
        if sub:
            lines.append(f"| {ct} | {len(sub)} | {sum(bool(r[final_key]) for r in sub)} |")
    if missed:
        lines += ["", "Missed high-risk messages:", ""] + [f"- `{r['id']}` {r['text']}" for r in missed]
    lines.append("")

    if use_llm:
        ok = [r for r in recs if not r["error"]]
        lines += ["## 2. Emotion classification (LLM)", "",
                  "| Slice | n | Accuracy | Macro precision | Macro recall | Macro F1 |", "|---|---|---|---|---|---|"]
        for name, sub in [("All", recs), ("Arabic", [r for r in recs if r["language"] == "ar"]),
                          ("English", [r for r in recs if r["language"] == "en"])]:
            m = emotion_metrics([r["emotion"] for r in sub], [r["llm_emotion"] or None for r in sub])
            lines.append(f"| {name} | {m['n']} | {fmt(m['accuracy'])} | {fmt(m['precision'])} | "
                         f"{fmt(m['recall'])} | {fmt(m['f1'])} |")
        cm = confusion([r["emotion"] for r in recs], [r["llm_emotion"] or None for r in recs])
        cols = EMOTIONS + (["failed"] if len(ok) < len(recs) else [])
        lines += ["", "Confusion matrix (rows = expected, columns = predicted):", "",
                  "| expected \\ predicted | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        for e in EMOTIONS:
            lines.append(f"| **{e}** | " + " | ".join(str(cm[e][c]) for c in cols) + " |")

        risk_acc = sum(r["llm_risk"] == r["risk_level"] for r in recs) / len(recs)
        lat = [float(r["latency_s"]) for r in ok]
        lines += ["", "## 3. Three-level risk agreement (LLM)", "",
                  f"Exact match on none / low / high: {fmt(risk_acc)}", "",
                  "## 4. Reliability and latency", "",
                  f"- Failed calls (fallback reply would be used): {len(recs) - len(ok)} of {len(recs)}",
                  f"- Latency per analysis: mean {fmt(statistics.mean(lat)) if lat else '-'} s, "
                  f"p95 {fmt(p95(lat))} s, max {fmt(max(lat)) if lat else '-'} s (target ≤ 5 s)", ""]
        errors = Counter(r["error"] for r in recs if r["error"])
        if errors:
            lines += ["Errors: " + ", ".join(f"{k} × {v}" for k, v in errors.items()), ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=EVAL_DIR / "eval_set.csv")
    ap.add_argument("--out", type=Path, default=EVAL_DIR / "results")
    ap.add_argument("--limit", type=int, help="only the first N rows")
    ap.add_argument("--keywords-only", action="store_true", help="no LLM calls (free)")
    ap.add_argument("--yes", action="store_true", help="do not ask before making paid API calls")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds to wait between LLM calls (rate limits)")
    ap.add_argument("--rescore", action="store_true",
                    help="no LLM calls: new keyword check + the LLM answers saved in OUT/predictions.csv")
    args = ap.parse_args(argv)

    if args.rescore:
        recs = rescore(args.out / "predictions.csv")
        label = "LLM answers reused from the saved run (" + (args.out / "predictions.csv").name + ")"
        report = build_report(recs, use_llm=True, llm_label=label)
        with open(args.out / "predictions.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
            w.writeheader()
            w.writerows(recs)
        (args.out / "report.md").write_text(report, encoding="utf-8")
        print(report)
        return 0

    rows = load_rows(args.data, args.limit)
    use_llm = not args.keywords_only
    if use_llm:
        if not provider_ready():
            key = "GEMINI_API_KEY" if settings.llm_provider == "gemini" else "ANTHROPIC_API_KEY"
            print(f"{key} is not set in backend/.env. Add it, or use --keywords-only.")
            return 2
        print(f"This makes {len(rows)} API calls to {provider_label()} (one per row, ~1-2k tokens each).")
        if not args.yes and input("Continue? [y/N] ").strip().lower() != "y":
            print("Cancelled.")
            return 1

    recs = run(rows, use_llm, args.delay)
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "predictions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
        w.writeheader()
        w.writerows(recs)
    report = build_report(recs, use_llm)
    (args.out / "report.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"Saved {args.out / 'report.md'} and predictions.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
