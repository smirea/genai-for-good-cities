// SPDX-License-Identifier: Apache-2.0
import { resolve } from "node:path";
import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: [
      {
        find: "@genai-cities/genie-ui/theme.css",
        replacement: resolve(__dirname, "../../../packages/genie-ui/src/theme.css"),
      },
      {
        find: "@genai-cities/genie-ui",
        replacement: resolve(__dirname, "../../../packages/genie-ui/src/index.ts"),
      },
    ],
  },
  server: {
    host: "127.0.0.1",
    port: 5102,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:3102",
        changeOrigin: true,
      },
    },
  },
});
