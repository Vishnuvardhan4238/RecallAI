import re


def spans(text, size, overlap):
    """Exact character offsets within a page or a plain-text document."""
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            lower = start + max(size // 2, overlap + 1)
            region = text[lower:end]
            boundaries = list(re.finditer(r"(?<=[.!?])\s+|\n+", region)) or list(re.finditer(r"\s+", region))
            if boundaries:
                end = lower + boundaries[-1].end()
        if text[start:end].strip():
            yield start, end
        if end == len(text):
            break
        start = end - overlap


def units(doc):
    pages = (doc.extraction_metadata or {}).get("pages", [])
    if pages:
        return {page["page_number"]: page["text"] for page in pages}
    return {None: doc.extracted_text or ""}
