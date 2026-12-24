import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  if (mode === "production" && !env.VITE_API_URL?.trim()) {
    // Do not fail the build: the site must still deploy so the owner can see the /status page.
    console.warn(
      "\n[J-AGRIC] VITE_API_URL is not set. The site will build but will not be connected to the API.\n" +
        "Set VITE_API_URL to your API address (for example https://j-agric-ai-api.onrender.com) and redeploy.\n",
    );
  }

  return {
    plugins: [react()],
    build: {
      rollupOptions: {
        output: {
          manualChunks: {
            "react-vendor": ["react", "react-dom", "react-router-dom"],
            charts: ["recharts"],
          },
        },
      },
    },
  };
});
