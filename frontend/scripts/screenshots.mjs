// Report screenshots (4.2.4): every screen, in Arabic and English, saved to docs/screenshots/.
//
//   cd backend && .venv/bin/python -m seed.demo     # once: realistic demo data
//   cd frontend && npm run build && npm run screenshots
//
// Needs the backend running and serving the built app (default http://localhost:8000; set BASE to change).
// Uses the Chrome installed on this machine (no browser download). Accounts and passwords are read
// from backend/.env: DEMO_USER_*, TEST_THERAPIST_*, ADMIN_*.
import { readFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const OUT = join(ROOT, "docs", "screenshots");
const BASE = process.env.BASE || "http://localhost:8000";
const DESKTOP = { width: 1280, height: 800 };
const MOBILE = { width: 390, height: 844 };

const env = Object.fromEntries(
  readFileSync(join(ROOT, "backend", ".env"), "utf8").split("\n")
    .filter((l) => l.includes("=") && !l.trim().startsWith("#"))
    .map((l) => [l.slice(0, l.indexOf("=")).trim(), l.slice(l.indexOf("=") + 1).trim()]),
);
const need = (k) => env[k] || (() => { throw new Error(`${k} missing in backend/.env (run python -m seed.demo?)`); })();

async function api(path, { token, body, method } = {}) {
  const r = await fetch(BASE + path, {
    method: method || (body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}
const login = async (email, password) => (await api("/api/auth/login", { body: { email, password } })).access_token;

const browser = await chromium.launch({ channel: "chrome", headless: true });
let count = 0;

async function shoot(lang, token, name, path, { viewport = DESKTOP, full = true, before } = {}) {
  const ctx = await browser.newContext({ viewport, deviceScaleFactor: 2, locale: lang === "ar" ? "ar-EG" : "en-US" });
  await ctx.addInitScript((l) => localStorage.setItem("uns_lang", l), lang);
  // The app keeps the login in an httpOnly cookie (path /api), so hand the browser that cookie.
  if (token) await ctx.addCookies([{ name: "uns_token", value: token, domain: new URL(BASE).hostname, path: "/api" }]);
  const page = await ctx.newPage();
  await page.goto(BASE + path, { waitUntil: "networkidle" });
  if (before) await before(page);
  await page.waitForTimeout(1200);                       // let charts finish animating
  const dir = join(OUT, lang);
  mkdirSync(dir, { recursive: true });
  await page.screenshot({ path: join(dir, `${name}.png`), fullPage: full });
  await ctx.close();
  count += 1;
  console.log(`  ${lang}/${name}.png`);
}

const user = await login(need("DEMO_USER_EMAIL"), need("DEMO_USER_PASSWORD"));
const doc = await login(need("TEST_THERAPIST_EMAIL"), need("TEST_THERAPIST_PASSWORD"));
const admin = await login(need("ADMIN_EMAIL"), need("ADMIN_PASSWORD"));

const sessions = await api("/api/sessions", { token: user });
const examSession = sessions.find((s) => s.title.includes("الامتحانات")) || sessions[0];
const exercise = (await api("/api/exercises", { token: user }))[0];
const post = (await api("/api/posts", { token: user })).find((p) => p.comment_count > 1);
const openFlag = (await api("/api/therapist/flags", { token: doc }))[0];

// The app follows each account's saved language, so switch the accounts for each pass.
const accounts = [user, doc, admin];
const original = await Promise.all(accounts.map(async (t) => (await api("/api/auth/me", { token: t })).language));
const setLanguage = (t, language) => api("/api/users/me", { token: t, method: "PATCH", body: { language } });

for (const lang of ["ar", "en"]) {
  console.log(`${lang}:`);
  await Promise.all(accounts.map((t) => setLanguage(t, lang)));
  await shoot(lang, null, "01-landing", "/");
  await shoot(lang, null, "02-register", "/register", { full: false });
  await shoot(lang, null, "03-login", "/login", { full: false });
  await shoot(lang, user, "04-dashboard", "/dashboard");
  await shoot(lang, user, "05-chat", `/chat/${examSession.id}`, { full: false });
  await shoot(lang, user, "06-exercises", "/exercises");
  await shoot(lang, user, "07-exercise-detail", `/exercises/${exercise.id}`);
  await shoot(lang, user, "08-mood", "/mood");
  await shoot(lang, user, "09-progress", "/progress");
  await shoot(lang, user, "10-community", "/community");
  if (post) await shoot(lang, user, "11-post-detail", `/community/${post.id}`);
  await shoot(lang, user, "12-account", "/account");
  await shoot(lang, doc, "13-therapist-cases", "/therapist");
  if (openFlag) await shoot(lang, doc, "14-therapist-case-detail", `/therapist/flags/${openFlag.id}`);
  await shoot(lang, admin, "15-admin-home", "/admin-home");
  await shoot(lang, user, "16-mobile-dashboard", "/dashboard", { viewport: MOBILE, full: false });
  await shoot(lang, user, "17-mobile-chat", `/chat/${examSession.id}`, { viewport: MOBILE, full: false });
}

await Promise.all(accounts.map((t, i) => setLanguage(t, original[i])));

// SQLAdmin panel (English only).
const ctx = await browser.newContext({ viewport: DESKTOP, deviceScaleFactor: 2 });
const page = await ctx.newPage();
await page.goto(`${BASE}/admin/login`);
await page.fill('input[name="username"]', need("ADMIN_EMAIL"));
await page.fill('input[name="password"]', need("ADMIN_PASSWORD"));
await Promise.all([page.waitForNavigation(), page.click('button[type="submit"]')]);
mkdirSync(join(OUT, "admin"), { recursive: true });
for (const [name, path] of [["18-admin-users", "/admin/user/list"], ["19-admin-exercises", "/admin/exercise/list"],
  ["20-admin-reports", "/admin/report/list"], ["21-admin-risk-flags", "/admin/risk-flag/list"]]) {
  await page.goto(BASE + path, { waitUntil: "networkidle" });
  await page.screenshot({ path: join(OUT, "admin", `${name}.png`), fullPage: false });
  count += 1;
  console.log(`  admin/${name}.png`);
}
await ctx.close();
await browser.close();
console.log(`Done: ${count} screenshots in docs/screenshots/`);
