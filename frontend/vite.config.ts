/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { viteStaticCopy } from "vite-plugin-static-copy";
import { defineConfig, type Plugin } from "vite";

// transformers.js bundles onnxruntime-web, whose default wasm URL makes Vite emit a 21 MB copy under
// dist/assets/. We never use it: env.backends.onnx.wasm.wasmPaths = "/ort/" (src/ai/skinModel.ts) points
// ORT at the copies below. Dropping the emitted file keeps the build small; the e2e test
// "AI model loads from /ort/ and /models/" proves the model still runs.
function dropUnusedOrtWasm(): Plugin {
  return {
    name: "drop-unused-ort-wasm",
    apply: "build",
    generateBundle(_options, bundle) {
      for (const name of Object.keys(bundle)) {
        if (/(^|\/)ort-wasm[^/]*\.wasm$/.test(name)) delete bundle[name];
      }
    },
  };
}

// Wasm runtimes are copied from node_modules so everything is served from our own origin.
// Only the .jsep build is requested at run time (checked by e2e/ai-model.spec.ts); it is the files onnxruntime-web (used by transformers.js 3.8.1) fetches at run time.
export default defineConfig({
  plugins: [
    react(),
    dropUnusedOrtWasm(),
    viteStaticCopy({
      targets: [
        { src: "node_modules/@mediapipe/tasks-vision/wasm/*", dest: "mediapipe/wasm" },
        { src: "node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.jsep.{mjs,wasm}", dest: "ort" },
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
