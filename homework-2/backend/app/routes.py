"""HTTP routes for the ticket API."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status

from .importers import MAX_IMPORT_BYTES, ImportFileError
from .models import (
    Category,
    ClassificationEvent,
    ClassifyResponse,
    ImportSummary,
    Priority,
    Source,
    Status,
    Ticket,
    TicketCreate,
    TicketList,
    TicketUpdate,
)
from .repository import TicketFilter
from .service import TicketNotFound, TicketService

router = APIRouter()

ERROR_RESPONSES = {
    400: {"description": "Validation failed or malformed file"},
    404: {"description": "Ticket not found"},
}


def get_service(request: Request) -> TicketService:
    return request.app.state.service


Svc = Annotated[TicketService, Depends(get_service)]


def _not_found(ticket_id: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Ticket {ticket_id} not found")


@router.post("/tickets", response_model=Ticket, status_code=201, tags=["Tickets"], responses=ERROR_RESPONSES)
def create_ticket(
    data: TicketCreate,
    svc: Svc,
    response: Response,
    auto_classify: Annotated[bool, Query(description="Run auto-classification on creation")] = False,
) -> Ticket:
    ticket = svc.create(data, auto_classify=auto_classify)
    response.headers["Location"] = f"/tickets/{ticket.id}"
    return ticket


@router.post("/tickets/import", response_model=ImportSummary, tags=["Tickets"], responses={
    400: {"description": "Malformed or unsupported file"},
    413: {"description": "File too large (max 5 MB)"},
})
async def import_tickets(
    svc: Svc,
    file: Annotated[UploadFile, File(description="CSV, JSON or XML file with tickets")],
    auto_classify: Annotated[bool, Query(description="Classify every imported ticket")] = False,
) -> ImportSummary:
    content = await file.read(MAX_IMPORT_BYTES + 1)
    if len(content) > MAX_IMPORT_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File is larger than 5 MB.")
    try:
        return svc.import_file(content, file.filename, file.content_type, auto_classify=auto_classify)
    except ImportFileError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/tickets", response_model=TicketList, tags=["Tickets"])
def list_tickets(
    svc: Svc,
    category: Annotated[list[Category] | None, Query()] = None,
    priority: Annotated[list[Priority] | None, Query()] = None,
    status_: Annotated[list[Status] | None, Query(alias="status")] = None,
    source: Source | None = None,
    assigned_to: Annotated[str | None, Query(description='Agent name; empty string = unassigned')] = None,
    tag: str | None = None,
    q: Annotated[str | None, Query(max_length=200, description="Search subject, description, customer")] = None,
    sort: Literal["created_at", "updated_at", "priority", "subject"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TicketList:
    flt = TicketFilter(category=category, priority=priority, status=status_, source=source,
                       assigned_to=assigned_to, tag=tag, q=q)
    # "Most urgent first" reads naturally as priority ascending rank, so flip for priority.
    descending = (order == "desc") != (sort == "priority")
    total, items = svc.repo.list(flt, sort=sort, descending=descending, limit=limit, offset=offset)
    return TicketList(total=total, limit=limit, offset=offset, items=items)


@router.get("/tickets/{ticket_id}", response_model=Ticket, tags=["Tickets"], responses=ERROR_RESPONSES)
def get_ticket(ticket_id: str, svc: Svc) -> Ticket:
    try:
        return svc.get(ticket_id)
    except TicketNotFound:
        raise _not_found(ticket_id) from None


@router.put("/tickets/{ticket_id}", response_model=Ticket, tags=["Tickets"], responses=ERROR_RESPONSES,
            description="Partial update: only the fields you send are changed. Changing category or "
                        "priority marks the ticket as a manual override.")
def update_ticket(ticket_id: str, data: TicketUpdate, svc: Svc) -> Ticket:
    try:
        return svc.update(ticket_id, data)
    except TicketNotFound:
        raise _not_found(ticket_id) from None


@router.delete("/tickets/{ticket_id}", status_code=204, tags=["Tickets"], responses=ERROR_RESPONSES)
def delete_ticket(ticket_id: str, svc: Svc) -> Response:
    try:
        svc.delete(ticket_id)
    except TicketNotFound:
        raise _not_found(ticket_id) from None
    return Response(status_code=204)


@router.post("/tickets/{ticket_id}/auto-classify", response_model=ClassifyResponse,
             tags=["Classification"], responses=ERROR_RESPONSES)
def auto_classify(
    ticket_id: str,
    svc: Svc,
    force: Annotated[bool, Query(description="Replace a manual override")] = False,
) -> ClassifyResponse:
    try:
        return svc.auto_classify(ticket_id, force=force)
    except TicketNotFound:
        raise _not_found(ticket_id) from None


@router.get("/tickets/{ticket_id}/classification-history", response_model=list[ClassificationEvent],
            tags=["Classification"], responses=ERROR_RESPONSES)
def classification_history(ticket_id: str, svc: Svc) -> list[ClassificationEvent]:
    try:
        return svc.history(ticket_id)
    except TicketNotFound:
        raise _not_found(ticket_id) from None


@router.get("/stats", tags=["Dashboard"])
def stats(svc: Svc) -> dict:
    return svc.repo.stats()


@router.get("/health", tags=["System"])
def health(svc: Svc) -> dict:
    return {"status": "ok", "tickets": svc.repo.count()}
