// Minimal service worker so the browser offers "Install app".
// It caches nothing: the app needs the server for login, chat and data.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
