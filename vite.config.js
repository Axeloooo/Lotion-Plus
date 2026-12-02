import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Keep the REACT_APP_* variable names the Netlify site already sets.
  envPrefix: "REACT_APP_",
  // Netlify publishes the build/ directory.
  build: { outDir: "build" },
  server: { port: 3000 },
  test: {
    environment: "jsdom",
    globals: true,
  },
});
