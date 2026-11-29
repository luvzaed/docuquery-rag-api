import io
from pathlib import PurePosixPath

from fastapi import HTTPException
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.config import MAX_CHUNKS, MAX_PDF_PAGES, MAX_TEXT_CHARACTERS, CHUNK_SIZE, CHUNK_OVERLAP
from app.services.chunker import chunk_text


def clean_filename(filename: str | None) -> str:
    # Strip client-side paths from either operating system.
    name = PurePosixPath((filename or "").replace("\\", "/")).name
    if not name or len(name) > 230 or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise HTTPException(status_code=400, detail="Provide a filename of 1 to 230 characters without control characters.")
    if PurePosixPath(name).suffix.lower() not in {".pdf", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail="Unsupported format. Upload a .pdf, .txt, or .md file.")
    return name


def extract_chunks(contents: bytes, filename: str) -> list[str]:
    """Parse and chunk in a worker thread, never on the ASGI event loop."""
    if filename.lower().endswith(".pdf"):
        if not contents.lstrip().startswith(b"%PDF-"):
            raise HTTPException(status_code=400, detail="The PDF is malformed or cannot be read.")
        try:
            reader = PdfReader(io.BytesIO(contents))
            if reader.is_encrypted:
                raise HTTPException(status_code=400, detail="Encrypted PDFs are not supported. Upload an unlocked copy.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise HTTPException(status_code=413, detail=f"PDFs may contain at most {MAX_PDF_PAGES} pages.")
            parts = []
            count = 0
            for page in reader.pages:
                text = page.extract_text() or ""
                count += len(text) + 1
                if count > MAX_TEXT_CHARACTERS:
                    raise HTTPException(status_code=413, detail="Extracted document text exceeds the processing limit.")
                parts.append(text)
            extracted_text = "\n".join(parts)
        except HTTPException:
            raise
        except (PyPdfError, ValueError, TypeError, KeyError, IndexError, OSError, RecursionError):
            raise HTTPException(status_code=400, detail="The PDF is malformed or cannot be read.") from None
    else:
        try:
            extracted_text = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Text and Markdown files must use UTF-8 encoding.") from None
    if "\x00" in extracted_text:
        raise HTTPException(status_code=400, detail="Document text cannot contain a NUL character.")
    if len(extracted_text) > MAX_TEXT_CHARACTERS:
        raise HTTPException(status_code=413, detail="Extracted document text exceeds the processing limit.")
    chunks = chunk_text(extracted_text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    if not chunks:
        raise HTTPException(status_code=400, detail="The file contains no readable text. Scanned PDFs require OCR first.")
    if len(chunks) > MAX_CHUNKS:
        raise HTTPException(status_code=413, detail="The document produces too many chunks. Split it into smaller files.")
    return chunks
