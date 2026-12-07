import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const css = readFileSync(new URL("../src/index.css", import.meta.url), "utf8")
const app = readFileSync(new URL("../src/App.tsx", import.meta.url), "utf8")
const light = css.match(/^:root\s*\{([^}]+)\}/m)?.[1]
const dark = [...css.matchAll(/:root:has\(> head > meta\[name="color-scheme"\]\[content="dark"\]\)\s*\{([^}]+)\}/gm)]
  .map((match) => match[1]).find((block) => block.includes("--rail:"))
assert.ok(light && dark, "Both theme token blocks must exist")

function token(block, name) {
  const value = block.match(new RegExp(`--${name}:\\s*(?:light-dark\\()?\\s*(#[0-9a-f]{6})`, "i"))?.[1]
  assert.ok(value, `Missing solid ${name} token`)
  return value
}

function luminance(hex) {
  const values = [1, 3, 5].map((offset) => parseInt(hex.slice(offset, offset + 2), 16) / 255)
    .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
  return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722
}

function ratio(first, second) {
  const [high, low] = [luminance(first), luminance(second)].sort((a, b) => b - a)
  return (high + 0.05) / (low + 0.05)
}

for (const [theme, block] of [["light", light], ["dark", dark]]) {
  const rail = token(block, "rail")
  for (const [state, color] of [["online", "success"], ["checking", "warning"], ["offline", "error"]]) {
    const foreground = token(block, `rail-status-${color}`)
    const measured = ratio(foreground, rail)
    assert.ok(measured >= 4.5, `${theme} ${state} text contrast ${measured.toFixed(2)}:1 is below 4.5:1`)
    assert.match(css, new RegExp(`\\.sidebar-health\\.health--${state}\\s*\\{\\s*color:\\s*var\\(--rail-status-${color}\\)`))
    assert.match(css, new RegExp(`\\.collapsed-health\\.health--${state}\\s*\\{\\s*color:\\s*var\\(--rail-status-${color}\\)`))
    console.log(`${theme} ${state}: ${measured.toFixed(2)}:1`)
  }
}

for (const label of ["Checking API", "API connected", "API unavailable"]) {
  assert.ok(app.includes(label), `Missing non-color status label: ${label}`)
}
assert.match(app, /collapsed-health health--\$\{health\}.*aria-label=\{healthLabels\[health\]\}/)
