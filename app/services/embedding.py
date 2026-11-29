from contextlib import contextmanager
from threading import Lock

from fastapi import HTTPException

from app.core.config import CHUNK_OVERLAP, EMBEDDING_MODEL, MAX_CHUNKS
from app.core.errors import ModelUnavailableError

_model = None
_model_lock = Lock()


@contextmanager
def _embedding_model():
    global _model
    try:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
            yield _model
    except HTTPException:
        raise
    except Exception:
        raise ModelUnavailableError("The embedding model could not be loaded or run.") from None


def _fits(model, text: str) -> bool:
    ids = model.tokenizer(text, add_special_tokens=True, truncation=False)["input_ids"]
    return len(ids) <= model.max_seq_length


def generate_embedding(text: str) -> list[float]:
    """Refuse inputs that encode() would silently truncate."""
    with _embedding_model() as model:
        if not _fits(model, text):
            raise HTTPException(422, "Text exceeds the embedding model's token limit. Shorten the query or upload the document as a file.")
        return model.encode(text).tolist()


def fit_upload_chunks(chunks: list[str]) -> list[str]:
    """Subdivide only oversized chunks and keep original characters and order."""
    fitted = []
    pending = list(reversed(chunks))
    with _embedding_model() as model:
        while pending:
            if len(fitted) + len(pending) > MAX_CHUNKS:
                raise HTTPException(413, "The document produces too many chunks. Split it into smaller files.")
            chunk = pending.pop()
            if _fits(model, chunk):
                fitted.append(chunk)
                continue
            midpoint = len(chunk) // 2
            overlap = min(CHUNK_OVERLAP, midpoint // 2)
            pending.extend((chunk[midpoint - overlap:], chunk[:midpoint]))
    return fitted
