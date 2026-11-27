import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "RESEARCH_API_")
  const proxy = {
    "^/api/(?:health$|research(?:/|$))": {
      target: env.RESEARCH_API_TARGET || "http://127.0.0.1:8000",
      rewrite: (path: string) => path.replace(/^\/api/, ""),
    },
  }

  return { plugins: [react()], server: { proxy }, preview: { proxy } }
})
