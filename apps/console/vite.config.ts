import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  envPrefix: ["VITE_", "CONTACT_"],
  plugins: [react()],
  test: { environment: "jsdom" },
  server: {
    host: "127.0.0.1",
    port: 43110,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:43111",
    },
  },
});
