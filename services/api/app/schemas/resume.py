from typing import Any

from pydantic import BaseModel, Field

from app.schemas.ats import JdMatch, Readability, Sections


class ResumeSummary(BaseModel):
    id: str
    source_type: str
    created_at: str
    updated_at: str
    has_pdf: bool
    word_count: int


class ResumeDetail(ResumeSummary):
    extracted_text: str
    structured_json: dict[str, Any] = Field(default_factory=dict)


class ResumeUpdate(BaseModel):
    extracted_text: str | None = None
    structured_json: dict[str, Any] | None = None


class ScratchResumeRequest(BaseModel):
    extracted_text: str = Field(min_length=1, max_length=200_000)
    structured_json: dict[str, Any] = Field(default_factory=dict)


class ScanRequest(BaseModel):
    jd_text: str = Field(default="", max_length=20_000)


class ScanResponse(BaseModel):
    id: str
    resume_id: str
    engine_version: str
    created_at: str
    estimated_score: int
    score_label: str = "estimate"
    readability: Readability
    sections: Sections
    jd_match: JdMatch


class ExportResponse(BaseModel):
    export_id: str
    resume_id: str
    status: str
    download_url: str | None = None
    allowance_remaining: int
    charged: bool


class OrderResponse(BaseModel):
    order_id: str
    razorpay_order_id: str | None
    key_id: str | None
    amount_paise: int
    currency: str = "INR"
    status: str
    stub: bool = False


class PaymentVerifyRequest(BaseModel):
    order_id: str
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentVerifyResponse(BaseModel):
    order_id: str
    status: str
    verified: bool
