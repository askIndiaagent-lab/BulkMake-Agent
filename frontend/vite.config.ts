import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

declare const process: { env: Record<string, string | undefined> };

// Allowed hostnames come from the environment so a preview/tunnel host can be
// permitted per process without hardcoding a machine-specific hostname here.
const extraHosts = (process.env.ACD_ALLOWED_HOSTS ?? "")
  .split(",")
  .map((h) => h.trim())
  .filter(Boolean);

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 3000,
    allowedHosts: extraHosts.length ? ["localhost", ...extraHosts] : undefined,
    proxy: {
      "/api": "http://127.0.0.1:8787",
    },
  },
});
