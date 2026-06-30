import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
// Build output goes into api/static_app so FastAPI can serve the compiled SPA.
// During dev, /v1/* and /healthz are proxied to the running FastAPI server.
export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: { "@": path.resolve(__dirname, "./src") },
    },
    server: {
        port: 5173,
        proxy: {
            "/v1": "http://localhost:8000",
            "/healthz": "http://localhost:8000",
            "/readyz": "http://localhost:8000",
        },
    },
    build: {
        outDir: path.resolve(__dirname, "../api/static_app"),
        emptyOutDir: true,
        chunkSizeWarningLimit: 700, // recharts is large but lazily-rendered; acceptable
        rollupOptions: {
            output: {
                manualChunks: {
                    react: ["react", "react-dom"],
                    charts: ["recharts"],
                    motion: ["framer-motion"],
                },
            },
        },
    },
});
