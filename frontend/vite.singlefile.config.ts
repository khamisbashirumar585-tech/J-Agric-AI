import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { viteSingleFile } from "vite-plugin-singlefile";
import { readFileSync } from "node:fs";

// Builds the whole website into ONE self-contained file: dist-single/index.html
// (scripts, styles and icon are inlined; page addresses use #/ so it works on any host).
const favicon = `data:image/svg+xml;base64,${readFileSync("public/favicon.svg").toString("base64")}`;

export default defineConfig({
  define: { "import.meta.env.VITE_ROUTER": JSON.stringify("hash") },
  plugins: [
    react(),
    viteSingleFile(),
    { name: "inline-favicon", transformIndexHtml: (html: string) => html.replace(/href="[^"]*favicon\.svg"/, `href="${favicon}"`) },
  ],
  build: { outDir: "dist-single", emptyOutDir: true },
});
