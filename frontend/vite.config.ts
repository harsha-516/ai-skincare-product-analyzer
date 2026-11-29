/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { viteStaticCopy } from "vite-plugin-static-copy";
import { defineConfig } from "vite";

// Wasm runtimes are copied from node_modules so everything is served from our own origin.
// ort-wasm-simd-threaded* are the files onnxruntime-web (used by transformers.js 3.8.1) fetches at run time.
export default defineConfig({
  plugins: [
    react(),
    viteStaticCopy({
      targets: [
        { src: "node_modules/@mediapipe/tasks-vision/wasm/*", dest: "mediapipe/wasm" },
        { src: "node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded*.{mjs,wasm}", dest: "ort" },
      ],
    }),
  ],
  server: { proxy: { "/api": "http://localhost:8000" } },
  build: { sourcemap: false },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
    css: false,
  },
});
