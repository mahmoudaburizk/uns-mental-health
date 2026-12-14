import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// In development the backend runs on :8000. Proxying /api and /admin keeps everything
// on one origin, so there is no CORS setup and the SQLAdmin session cookie just works.
const backend = process.env.UNS_BACKEND || "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": backend,
      "/admin": backend,
    },
  },
});
