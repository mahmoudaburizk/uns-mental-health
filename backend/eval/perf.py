"""Response-time check for the non-chat endpoints (report 4.3.3, target <= 2 s).

Needs the backend running. Logs in as TEST_USER_EMAIL / TEST_USER_PASSWORD from backend/.env
(or --email / UNS_PERF_PASSWORD) and calls each endpoint N times.
Chat latency is measured by eval/evaluate.py, since it is dominated by the LLM call.

    .venv/bin/python -m eval.perf                       # http://localhost:8000, 50 requests each
    .venv/bin/python -m eval.perf --base https://uns.example.com -n 20
"""
import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from pathlib import Path

from eval.evaluate import p95

ENDPOINTS = ["/api/auth/me", "/api/exercises", "/api/me/exercises", "/api/mood?days=30",
             "/api/progress?days=30", "/api/posts", "/api/sessions", "/api/users/me/flags"]


def read_env(path: Path) -> dict:
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def call(base: str, path: str, token: str = "", body: dict = None) -> dict:
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def main(argv=None) -> int:
    env = read_env(Path(__file__).resolve().parent.parent / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("-n", type=int, default=50)
    ap.add_argument("--email", default=env.get("TEST_USER_EMAIL"))
    args = ap.parse_args(argv)
    password = os.environ.get("UNS_PERF_PASSWORD") or env.get("TEST_USER_PASSWORD")
    if not args.email or not password:
        print("Set TEST_USER_EMAIL and TEST_USER_PASSWORD in backend/.env (or --email + UNS_PERF_PASSWORD).")
        return 2

    token = call(args.base, "/api/auth/login", body={"email": args.email, "password": password})["access_token"]
    print(f"| Endpoint | n | Mean (ms) | p95 (ms) | Max (ms) |\n|---|---|---|---|---|")
    worst = 0.0
    for path in ENDPOINTS:
        times = []
        for _ in range(args.n):
            start = time.perf_counter()
            call(args.base, path, token)
            times.append((time.perf_counter() - start) * 1000)
        worst = max(worst, p95(times))
        print(f"| `GET {path}` | {args.n} | {statistics.mean(times):.0f} | {p95(times):.0f} | {max(times):.0f} |")
    print(f"\nWorst p95: {worst:.0f} ms -> {'PASS' if worst <= 2000 else 'FAIL'} (target <= 2000 ms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
