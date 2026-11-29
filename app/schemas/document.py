from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentBase(BaseModel):
    title: str
    content: str


class DocumentCreate(DocumentBase):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=500, description="One short chunk. Use /documents/upload for longer documents.")

    @field_validator("title", "content")
    @classmethod
    def exclude_null_character(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Document text cannot contain a NUL character.")
        return value


class DocumentResponse(DocumentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    # Keep older rows with null timestamps readable.
    created_at: datetime | None = None
