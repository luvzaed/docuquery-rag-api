from pydantic import BaseModel, ConfigDict, Field


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    query: str = Field(min_length=2, max_length=1000, description="The search query or question")
    limit: int = Field(default=3, ge=1, le=10, description="Max chunks to retrieve")


class SearchResult(BaseModel):
    id: int
    title: str
    content: str
    similarity_score: float


class QueryResponse(BaseModel):
    query: str
    results: list[SearchResult]
