"""Domain models and validation rules for support tickets."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Category(str, Enum):
    ACCOUNT_ACCESS = "account_access"
    TECHNICAL_ISSUE = "technical_issue"
    BILLING_QUESTION = "billing_question"
    FEATURE_REQUEST = "feature_request"
    BUG_REPORT = "bug_report"
    OTHER = "other"


class Priority(str, Enum):
    URGENT = "urgent"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Status(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Source(str, Enum):
    WEB_FORM = "web_form"
    EMAIL = "email"
    API = "api"
    CHAT = "chat"
    PHONE = "phone"


class DeviceType(str, Enum):
    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"


# Order used for sorting by priority (most urgent first).
PRIORITY_RANK = {Priority.URGENT: 0, Priority.HIGH: 1, Priority.MEDIUM: 2, Priority.LOW: 3}

Str100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Str200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]

MAX_TAGS = 20
MAX_TAG_LEN = 50


def _normalize_tags(tags: list[str] | None) -> list[str] | None:
    """Lower-case, trim, drop empties and duplicates (keeping order), enforce limits."""
    if tags is None:
        return None
    out: list[str] = []
    for raw in tags:
        if not isinstance(raw, str):
            raise ValueError("each tag must be a string")
        tag = raw.strip().lower()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LEN:
            raise ValueError(f"tag '{tag[:20]}...' is longer than {MAX_TAG_LEN} characters")
        if tag not in out:
            out.append(tag)
    if len(out) > MAX_TAGS:
        raise ValueError(f"at most {MAX_TAGS} tags are allowed")
    return out


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=False)

    source: Source = Source.API
    browser: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    device_type: DeviceType | None = None


class TicketCreate(BaseModel):
    """Payload for creating a ticket (and for each imported record)."""

    model_config = ConfigDict(extra="forbid")

    customer_id: Str100
    customer_email: EmailStr
    customer_name: Str200
    subject: Subject
    description: Description
    category: Category | None = None
    priority: Priority | None = None
    status: Status = Status.NEW
    assigned_to: Str100 | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: Metadata = Field(default_factory=Metadata)

    @field_validator("tags", mode="before")
    @classmethod
    def _tags(cls, v):
        if v is None:
            return []
        if isinstance(v, str):  # tolerate "a;b" or "a,b" from loose sources
            v = [p for chunk in v.split(";") for p in chunk.split(",")]
        return _normalize_tags(v)


class TicketUpdate(BaseModel):
    """Partial update: only the fields that are sent are changed."""

    model_config = ConfigDict(extra="forbid")

    customer_id: Str100 | None = None
    customer_email: EmailStr | None = None
    customer_name: Str200 | None = None
    subject: Subject | None = None
    description: Description | None = None
    category: Category | None = None
    priority: Priority | None = None
    status: Status | None = None
    assigned_to: Str100 | None = None
    tags: list[str] | None = None
    metadata: Metadata | None = None

    @field_validator("tags", mode="before")
    @classmethod
    def _tags(cls, v):
        return _normalize_tags(v)


class Classification(BaseModel):
    category: Category
    priority: Priority
    confidence: float = Field(ge=0, le=1)
    category_confidence: float = Field(ge=0, le=1)
    priority_confidence: float = Field(ge=0, le=1)
    reasoning: str
    keywords_found: list[str]
    classified_at: datetime = Field(default_factory=utcnow)


class Ticket(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    customer_id: str
    customer_email: EmailStr
    customer_name: str
    subject: str
    description: str
    category: Category = Category.OTHER
    priority: Priority = Priority.MEDIUM
    status: Status = Status.NEW
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    resolved_at: datetime | None = None
    assigned_to: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: Metadata = Field(default_factory=Metadata)
    classification: Classification | None = None
    manual_override: bool = False


class ClassificationEvent(BaseModel):
    """One entry of a ticket's classification decision log."""

    timestamp: datetime = Field(default_factory=utcnow)
    trigger: str  # on_create | on_import | auto_classify | manual_override
    category: Category
    priority: Priority
    confidence: float | None = None
    keywords_found: list[str] = Field(default_factory=list)
    applied: bool
    previous_category: Category | None = None
    previous_priority: Priority | None = None
    note: str | None = None


class ClassifyResponse(BaseModel):
    ticket_id: str
    category: Category
    priority: Priority
    confidence: float
    category_confidence: float
    priority_confidence: float
    reasoning: str
    keywords_found: list[str]
    applied: bool
    ticket: Ticket


class ImportRecordError(BaseModel):
    record: int  # 1-based record number in the file
    line: int | None = None  # CSV line number (header = line 1)
    errors: list[dict[str, str]]


class ImportSummary(BaseModel):
    format: str
    total: int
    successful: int
    failed: int
    created_ids: list[str]
    errors: list[ImportRecordError]


class TicketList(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[Ticket]
