/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  // Sous-chemin de publication : « / » en local, « /<dépôt>/ » sur GitHub Pages.
  base: process.env.VITE_BASE ?? "/",
  plugins: [react(), tailwindcss()],
  // L'API n'autorise que http://localhost:5173 (CORS) : on garde exactement cette origine.
  server: { host: "localhost", port: 5173, strictPort: true },
  preview: { host: "localhost", port: 5173, strictPort: true },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    restoreMocks: true,
  },
});
