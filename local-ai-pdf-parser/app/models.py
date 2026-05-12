from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):
    doc_id: str
    filename: str
    status: str


class ParseRequest(BaseModel):
    force: bool = False
    use_vision: bool = True
    vision_provider: str = "kimi"
    max_workers: int = 2
    markdown_mode: str = "hybrid"


class ParseResponse(BaseModel):
    job_id: str
    doc_id: str
    status: str


class JobStatusResponse(BaseModel):
    job_id: str
    doc_id: str
    status: str
    progress: dict


class DocumentListItem(BaseModel):
    doc_id: str
    filename: str
    status: str
    page_count: Optional[int]
    created_at: str
