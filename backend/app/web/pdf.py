from datetime import datetime
from io import BytesIO

from pypdf import PdfReader

from app.models.source import Source


def extract_pdf(body: bytes, url, retrieved_at: datetime) -> Source | None:
    reader = PdfReader(BytesIO(body), strict=False)
    pages: list[str] = []
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(text)
    if not pages:
        return None
    title = (reader.metadata.title if reader.metadata else None) or str(url)
    return Source(url=url, title=title, extracted_text="\n\n".join(pages), content_type="application/pdf", retrieved_at=retrieved_at)

