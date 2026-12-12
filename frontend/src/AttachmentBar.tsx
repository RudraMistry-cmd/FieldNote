import { useRef, useState } from "react"
import { FileText, Globe, Image as ImageIcon, Link2, Paperclip, Plus, X } from "lucide-react"
import type { AttachmentInput } from "./research"
import "./attachments.css"

const MAX_ATTACHMENTS = 6
const MAX_FILE_BYTES = 4 * 1024 * 1024

function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ""))
    reader.onerror = () => reject(new Error(`Could not read ${file.name}.`))
    reader.readAsDataURL(file)
  })
}

function isTextFile(file: File): boolean {
  if (file.type.startsWith("text/")) return true
  if (["application/json", "application/xml", "application/javascript"].includes(file.type)) return true
  return /\.(txt|md|markdown|csv|json|py|ts|tsx|js|jsx|yml|yaml|xml|html|css|sql)$/i.test(file.name)
}

async function filesToAttachments(files: FileList | File[], existingCount = 0, existingBytes = 0): Promise<{ items: AttachmentInput[]; error?: string }> {
  const list = Array.from(files)
  const items: AttachmentInput[] = []
  let error: string | undefined
  for (const file of list) {
    if (existingCount + items.length >= MAX_ATTACHMENTS) {
      error = `You can attach up to ${MAX_ATTACHMENTS} items per question.`
      break
    }
    if (file.size > MAX_FILE_BYTES) {
      error = `${file.name} exceeds the 4 MB attachment limit.`
      continue
    }
    if (existingBytes + items.reduce((sum, item) => sum + (item.size_bytes ?? 0), 0) + file.size > 2 * MAX_FILE_BYTES) {
      error = "Attachments together may not exceed 8 MB per question."
      continue
    }
    if (file.type.startsWith("image/")) {
      if (!["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type)) {
        error = `${file.name} is not a supported image format.`
        continue
      }
      const dataUrl = await readAsDataUrl(file)
      items.push({
        kind: "image",
        name: file.name || "pasted-image.png",
        mime_type: file.type || "image/png",
        size_bytes: file.size,
        data_base64: dataUrl,
        preview_url: dataUrl,
      })
    } else if (isTextFile(file)) {
      const contentText = await file.text()
      if (contentText.length > 120_000) {
        error = `${file.name} exceeds the 120,000 character text limit.`
        continue
      }
      if (!contentText.trim()) {
        error = `${file.name} is empty.`
        continue
      }
      items.push({
        kind: "file",
        name: file.name,
        mime_type: file.type || "text/plain",
        size_bytes: file.size,
        content_text: contentText,
      })
    } else {
      if (file.type !== "application/pdf" && !/\.pdf$/i.test(file.name)) {
        error = `${file.name} is unsupported. Attach a PDF, text file, or supported image.`
        continue
      }
      const dataUrl = await readAsDataUrl(file)
      items.push({
        kind: "file",
        name: file.name,
        mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
        data_base64: dataUrl,
      })
    }
  }
  return { items, error }
}

interface AttachmentBarProps {
  attachments: AttachmentInput[]
  onChange: (next: AttachmentInput[]) => void
  disabled?: boolean
}

export function AttachmentBar({ attachments, onChange, disabled = false }: AttachmentBarProps) {
  const fileInput = useRef<HTMLInputElement>(null)
  const [linkOpen, setLinkOpen] = useState(false)
  const [linkValue, setLinkValue] = useState("")
  const [error, setError] = useState<string | null>(null)

  async function handleFiles(files: FileList | null) {
    if (!files || !files.length) return
    setError(null)
    try {
      const result = await filesToAttachments(files, attachments.length,
        attachments.reduce((sum, item) => sum + (item.size_bytes ?? 0), 0))
      if (result.error) setError(result.error)
      if (result.items.length) onChange([...attachments, ...result.items].slice(0, MAX_ATTACHMENTS))
    } catch {
      setError("A selected file could not be read. Choose a supported PDF, text file, or image.")
    } finally {
      if (fileInput.current) fileInput.current.value = ""
    }
  }

  function addLink() {
    const raw = linkValue.trim()
    if (!raw) return
    try {
      const parsed = new URL(raw)
      if (!["http:", "https:"].includes(parsed.protocol)) {
        setError("Only public http:// or https:// links can be attached.")
        return
      }
      if (attachments.length >= MAX_ATTACHMENTS) {
        setError(`You can attach up to ${MAX_ATTACHMENTS} items per question.`)
        return
      }
      setError(null)
      onChange([...attachments, { kind: "link", name: parsed.hostname, url: parsed.toString() }])
      setLinkValue("")
      setLinkOpen(false)
    } catch {
      setError("Enter a valid https:// URL.")
    }
  }

  function removeAt(index: number) {
    setError(null)
    onChange(attachments.filter((_, i) => i !== index))
  }

  return (
    <div className="attachment-bar">
      <div className="attachment-triggers">
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          accept="image/png,image/jpeg,image/webp,image/gif,.pdf,.txt,.md,.csv,.json,.py,.ts,.tsx,.js,.jsx,.yml,.yaml,.xml,.html,.sql"
          disabled={disabled}
          onChange={(event) => void handleFiles(event.target.files)}
        />
        <button
          type="button"
          className="attachment-btn"
          disabled={disabled || attachments.length >= MAX_ATTACHMENTS}
          onClick={() => fileInput.current?.click()}
          title="Attach files, PDFs, or photos"
        >
          <Paperclip aria-hidden="true" size={14} /> File / Photo
        </button>
        <button
          type="button"
          className="attachment-btn"
          disabled={disabled || attachments.length >= MAX_ATTACHMENTS}
          aria-expanded={linkOpen}
          onClick={() => setLinkOpen((open) => !open)}
          title="Attach a reference link"
        >
          <Link2 aria-hidden="true" size={14} /> Link
        </button>
      </div>
      {linkOpen ? (
        <div className="attachment-link-row">
          <label htmlFor="attachment-reference-url">Reference URL</label>
          <input
            id="attachment-reference-url"
            type="url"
            value={linkValue}
            placeholder="https://example.com/spec-or-paper"
            disabled={disabled}
            onChange={(event) => { setLinkValue(event.target.value); setError(null) }}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault()
                addLink()
              }
            }}
          />
          <button type="button" className="attachment-add-btn" onClick={addLink} disabled={disabled || !linkValue.trim()}>
            <Plus aria-hidden="true" size={14} /> Add
          </button>
        </div>
      ) : null}
      {attachments.length ? (
        <>
          <ul className="attachment-chips" aria-label="Attached files and links">
            {attachments.map((item, index) => (
              <li key={`${item.kind}-${item.name}-${index}`} className="attachment-chip">
                {item.kind === "image" && item.preview_url ? (
                  <img src={item.preview_url} alt="" className="attachment-thumb" />
                ) : item.kind === "image" ? (
                  <ImageIcon aria-hidden="true" size={14} />
                ) : item.kind === "link" ? (
                  <Globe aria-hidden="true" size={14} />
                ) : (
                  <FileText aria-hidden="true" size={14} />
                )}
                <span className="attachment-name" title={item.url || item.name}>{item.name}</span>
                <button type="button" className="attachment-remove" aria-label={`Remove ${item.name}`} disabled={disabled} onClick={() => removeAt(index)}>
                  <X aria-hidden="true" size={13} />
                </button>
              </li>
            ))}
          </ul>
          <p className="attachment-note">Attached material is retained with its research run. Images are sent to the model selected in Settings for transcription.</p>
        </>
      ) : null}
      {error ? <p className="attachment-error" role="alert">{error}</p> : null}
    </div>
  )
}
