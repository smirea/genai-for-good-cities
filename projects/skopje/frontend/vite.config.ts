// SPDX-License-Identifier: Apache-2.0
import { fileURLToPath, URL } from "node:url";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: [
      {
        find: "@genai-cities/genie-ui/theme.css",
        replacement: fileURLToPath(new URL("../../../packages/genie-ui/src/theme.css", import.meta.url)),
      },
      {
        find: "@genai-cities/genie-ui",
        replacement: fileURLToPath(new URL("../../../packages/genie-ui/src/index.ts", import.meta.url)),
      },
    ],
  },
  server: {
    host: "127.0.0.1",
    port: 5103,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:3103",
        changeOrigin: true,
      },
    },
  },
});
