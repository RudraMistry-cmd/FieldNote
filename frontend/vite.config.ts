import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"
import type { ProxyOptions } from "vite"

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "RESEARCH_API_")
  const backend = {
    target: env.RESEARCH_API_TARGET || "http://127.0.0.1:8000",
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  }
  const proxy: Record<string, ProxyOptions> = {
    "^/api/(?:health(?:\\?|$)|research(?:[/?]|$)|v1/(?:conversations|projects|graph|analysis|workflows|monitors)(?:[/?]|$))": backend,
    "^/api/settings/model(?:[/?]|$)": {
      ...backend,
      bypass: (request) => {
        const remote = request.socket.remoteAddress ?? ""
        return /^(?:::1|(?:::ffff:)?127(?:\.\d{1,3}){3})$/.test(remote) ? undefined : false
      },
    },
  }

  return { plugins: [react()], server: { proxy }, preview: { proxy } }
})
