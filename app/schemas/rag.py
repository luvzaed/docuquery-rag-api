from pydantic import BaseModel, Field

from app.schemas.query import SearchResult


class RAGResponse(BaseModel):
    question: str
    answer: str
    sources: list[str] = Field(description="Unique retrieved document titles; these are not proof that every source supports the answer.")
    citations: list[SearchResult] = Field(description="Retrieved chunks referenced by [chunk:ID] in the answer. Claims still require verification.")
