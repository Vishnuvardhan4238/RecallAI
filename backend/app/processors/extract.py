from dataclasses import dataclass
from io import BytesIO
from zipfile import ZipFile

import pymupdf
from docx import Document as WordDocument
from docx.table import Table


@dataclass
class Extraction:
    text: str
    pages: list[dict]


class ExtractionFailure(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def extract_pdf(data: bytes) -> Extraction:
    try:
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise ExtractionFailure("encrypted_pdf", "This PDF requires a password.")
            pages = [
                {"page_number": index + 1, "text": page.get_text("text").strip()}
                for index, page in enumerate(document)
            ]
    except ExtractionFailure:
        raise
    except Exception as error:
        raise ExtractionFailure("invalid_pdf", "The PDF could not be read.") from error
    text = "\n\n".join(page["text"] for page in pages if page["text"])
    if not text.strip():
        raise ExtractionFailure("ocr_required", "This PDF has no extractable text.")
    return Extraction(text=text, pages=pages)


def extract_docx(data: bytes) -> Extraction:
    try:
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(item.file_size for item in entries) > 50 * 1024 * 1024:
                raise ExtractionFailure("docx_too_complex", "This Word file is too large after expansion.")
            if any(item.filename.startswith("/") or ".." in item.filename.split("/") for item in entries):
                raise ExtractionFailure("invalid_docx", "The Word file contains an unsafe path.")
            if "word/document.xml" not in archive.namelist():
                raise ExtractionFailure("invalid_docx", "The Word file has no document content.")
        document = WordDocument(BytesIO(data))
        lines = []
        for block in document.iter_inner_content():
            if isinstance(block, Table):
                lines.extend(" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows)
            elif block.text.strip():
                lines.append(block.text.strip())
        text = "\n".join(line for line in lines if line.strip())
    except ExtractionFailure:
        raise
    except Exception as error:
        raise ExtractionFailure("invalid_docx", "The Word file could not be read.") from error
    if not text:
        raise ExtractionFailure("empty_document", "The Word file has no readable text.")
    return Extraction(text=text, pages=[])


def extract_txt(data: bytes) -> Extraction:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = data.decode("cp1252")
        except UnicodeDecodeError as error:
            raise ExtractionFailure("invalid_text", "The text encoding could not be read.") from error
    if "\x00" in text or not text.strip():
        raise ExtractionFailure("invalid_text", "The text file has no readable content.")
    return Extraction(text=text.replace("\r\n", "\n").replace("\r", "\n"), pages=[])


def extract(extension: str, data: bytes) -> Extraction:
    return {
        ".pdf": extract_pdf,
        ".docx": extract_docx,
        ".txt": extract_txt,
    }[extension](data)
