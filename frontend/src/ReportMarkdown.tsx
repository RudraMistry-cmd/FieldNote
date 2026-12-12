import type { ComponentProps } from "react"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"

type Props = ComponentProps<typeof ReactMarkdown>

export default function ReportMarkdown(props: Props) {
  return <ReactMarkdown {...props} remarkPlugins={[remarkGfm, ...(props.remarkPlugins ?? [])]} />
}
