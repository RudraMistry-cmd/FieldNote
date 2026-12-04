// Exercise Vite's real development proxy with a local, credential-free stub.

import assert from "node:assert/strict"
import { spawn } from "node:child_process"
import { createServer as createHttpServer } from "node:http"
import { fileURLToPath } from "node:url"
import { createServer as createViteServer } from "vite"

const root = fileURLToPath(new URL("../", import.meta.url))
const requests = []
const job = {
  job_id: "00000000-0000-4000-8000-000000000018",
  status: "partial",
  request: { question: "Compare SQLite and PostgreSQL for concurrent writes." },
  task_name: "Proxy history fixture",
  archived: false,
  created_at: "2026-12-04T00:00:00Z",
  updated_at: "2026-12-04T00:00:00Z",
}
const backend = createHttpServer((request, response) => {
  requests.push(request.url)
  response.setHeader("Content-Type", "application/json")
  if (request.url?.startsWith("/research?")) {
    response.end(JSON.stringify([job]))
  } else if (request.url?.startsWith("/v1/conversations")) {
    response.end(JSON.stringify([]))
  } else if (request.url?.startsWith("/health")) {
    response.end(JSON.stringify({ status: "ok" }))
  } else {
    response.end(JSON.stringify({ path: request.url }))
  }
})
await new Promise((resolve) => backend.listen(0, "127.0.0.1", resolve))
const backendPort = backend.address().port
process.env.RESEARCH_API_TARGET = `http://127.0.0.1:${backendPort}`
let vite
try {
  vite = await createViteServer({ root, server: { host: "127.0.0.1", port: 0 }, logLevel: "error" })
  await vite.listen()
  const url = `http://127.0.0.1:${vite.httpServer.address().port}`
  const checks = [
    ["/api/research?limit=50&include_archived=true", "/research?limit=50&include_archived=true"],
    ["/api/health?probe=1", "/health?probe=1"],
    ["/api/settings/model?tab=cloud", "/settings/model?tab=cloud"],
    ["/api/v1/conversations?limit=5", "/v1/conversations?limit=5"],
  ]
  for (const [path, expected] of checks) {
    const response = await fetch(url + path)
    assert.equal(response.status, 200, path)
    assert.match(response.headers.get("content-type") ?? "", /application\/json/, path)
    await response.json()
    assert.equal(requests.at(-1), expected, path)
  }
  const count = requests.length
  await fetch(url + "/api/researching?foo=bar")
  assert.equal(requests.length, count, "Unrelated paths must not reach the backend")

  if (process.argv.includes("--browser")) {
    const python = process.env.FIELDNOTE_TEST_PYTHON || "python"
    await new Promise((resolve, reject) => {
      const browser = spawn(python, [fileURLToPath(new URL("proxy_history_browser.py", import.meta.url)), url],
        { stdio: "inherit", cwd: root })
      browser.on("error", reject)
      browser.on("exit", (code) => code === 0 ? resolve() : reject(new Error(`Browser check exited ${code}`)))
    })
  }
  console.log("Proxy paths and queries reached the stub; unrelated route stayed local.")
} finally {
  await vite?.close()
  await new Promise((resolve) => backend.close(resolve))
}
