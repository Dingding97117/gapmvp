"""Pydantic request and response models.

The API is intentionally small; complex result payloads are assembled as
plain dictionaries in ``main.py`` so that the evidence structure can evolve
without response-model filtering surprises.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    direction: Optional[str] = Field(default="", max_length=500)


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    direction: Optional[str] = Field(default=None, max_length=500)


class RunRequest(BaseModel):
    provider: Optional[str] = Field(
        default=None, description="mock 或 deepseek；缺省使用 LLM_PROVIDER"
    )


class QuotaUpdate(BaseModel):
    amount_cny: float = Field(default=0, ge=0, le=1_000_000)
    period: str = Field(default="monthly", pattern="^(monthly|total)$")


class PlanUpdate(BaseModel):
    notes: Dict[str, str] = Field(default_factory=dict)
    topic: Optional[str] = Field(default=None, max_length=500)


class PlanScaffoldRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=500)


class HealthResponse(BaseModel):
    status: str
    provider_configured: bool
    version: str
    default_provider: str
    deepseek_model: str
    custom_configured: bool = False
    custom_label: str = ""
    custom_model: str = ""
    min_papers: int = 2
    max_papers: int = 100


class ModelConfigUpdate(BaseModel):
    label: str = Field(default="自定义模型", max_length=80)
    base_url: str = Field(..., min_length=1, max_length=500)
    model: str = Field(..., min_length=1, max_length=200)
    api_key: Optional[str] = Field(default="", max_length=500)


class RunOut(BaseModel):
    id: int
    project_id: int
    provider: str
    status: str
    stage: Optional[str] = None
    progress: int = 0
    message: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
    created_at: str
    finished_at: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    direction: Optional[str] = ""
    created_at: str
    document_count: Optional[int] = None
    parsed_count: Optional[int] = None
    run: Optional[RunOut] = None


class DocumentOut(BaseModel):
    id: int
    project_id: int
    filename: str
    size: int
    sha256: Optional[str] = None
    page_count: int = 0
    status: str
    error: Optional[str] = None
    ocr_used: bool = False
    created_at: str


class UploadFailed(BaseModel):
    filename: str
    reason: str


class UploadResponse(BaseModel):
    uploaded: List[DocumentOut]
    failed: List[UploadFailed]
    total: int


class SampleResponse(BaseModel):
    copied: int
    skipped: int
    failed: List[UploadFailed]
    documents: List[DocumentOut]


class ProjectDetailOut(BaseModel):
    project: ProjectOut
    documents: List[DocumentOut]
    run: Optional[RunOut] = None
    document_count: int
    parsed_count: int
