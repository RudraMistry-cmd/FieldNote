from datetime import datetime
from io import BytesIO

from pypdf import PdfReader

from app.models.source import Source


def extract_pdf(body: bytes, url, retrieved_at: datetime) -> Source | None:
    reader = PdfReader(BytesIO(body), strict=False)
    page_models = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            page_models.append({"page_number": number, "text": text})
    if not page_models:
        return None
    title = (reader.metadata.title if reader.metadata else None) or str(url)
    return Source(url=str(url), title=title, extracted_text="\n\n".join(item["text"] for item in page_models), content_type="application/pdf", retrieved_at=retrieved_at, pages=page_models)

