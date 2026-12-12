export const readingLevels = {
  "as-written": { label: "As written", instruction: "" },
  introductory: { label: "Introductory", instruction: "Explain for someone new to the topic. Define specialized terms and include a concrete example where relevant." },
  technical: { label: "Technical", instruction: "Assume familiarity with the fundamentals. Include technical details, trade-offs, and relevant version constraints." },
} as const

export type ReadingLevel = keyof typeof readingLevels

export const searchLanguages = {
  en: "English", es: "Spanish", fr: "French", de: "German", hi: "Hindi", auto: "Automatic",
} as const

export const reportLanguages = {
  auto: "Match the question",
  en: "English",
  hi: "Hindi",
  es: "Spanish",
  fr: "French",
  de: "German",
  ja: "Japanese",
  zh: "Chinese",
  pt: "Portuguese",
  ko: "Korean",
} as const

const SEARCH_LANGUAGE_KEY = "fieldnote.search-language.v1"
const REPORT_LANGUAGE_KEY = "fieldnote.report-language.v1"

export function readPreferredLanguage(): keyof typeof searchLanguages {
  try {
    const saved = localStorage.getItem(SEARCH_LANGUAGE_KEY)
    return saved && saved in searchLanguages ? saved as keyof typeof searchLanguages : "en"
  } catch { return "en" }
}

export function savePreferredLanguage(language: keyof typeof searchLanguages) {
  try { localStorage.setItem(SEARCH_LANGUAGE_KEY, language) } catch { /* Storage is optional. */ }
}

export function readPreferredReportLanguage(): keyof typeof reportLanguages {
  try {
    const saved = localStorage.getItem(REPORT_LANGUAGE_KEY)
    return saved && saved in reportLanguages ? saved as keyof typeof reportLanguages : "auto"
  } catch { return "auto" }
}

export function savePreferredReportLanguage(language: keyof typeof reportLanguages) {
  try { localStorage.setItem(REPORT_LANGUAGE_KEY, language) } catch { /* Storage is optional. */ }
}

export function questionDetails(question: string): { title: string; level: ReadingLevel } {
  for (const level of ["introductory", "technical"] as const) {
    const suffix = `\n\n${readingLevels[level].instruction}`
    if (question.endsWith(suffix)) return { title: question.slice(0, -suffix.length), level }
  }
  return { title: question, level: "as-written" }
}

const dateFormats = {
  day: new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }),
  full: new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }),
  time: new Intl.DateTimeFormat(undefined, { timeStyle: "short" }),
}

export function formatDate(value: string, format: keyof typeof dateFormats = "full") {
  const date = new Date(value)
  return Number.isFinite(date.getTime()) ? dateFormats[format].format(date) : "Date unavailable"
}
