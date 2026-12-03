"""Business logic: ticket lifecycle, classification and bulk import."""

from __future__ import annotations

import json
import logging

from pydantic import ValidationError

from .classifier import classify
from .importers import parse_file
from .models import (
    Category,
    ClassificationEvent,
    ClassifyResponse,
    ImportRecordError,
    ImportSummary,
    Priority,
    Status,
    Ticket,
    TicketCreate,
    TicketUpdate,
    utcnow,
)
from .repository import TicketRepository

log = logging.getLogger("tickets.classification")

TERMINAL = {Status.RESOLVED, Status.CLOSED}


class TicketNotFound(LookupError):
    pass


def format_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    out = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"] if p != "body") or "record"
        msg = err["msg"].removeprefix("Value error, ")
        out.append({"field": loc, "message": msg})
    return out


class TicketService:
    def __init__(self, repo: TicketRepository) -> None:
        self.repo = repo

    # ------------------------------------------------------------ helpers
    def _get(self, ticket_id: str) -> Ticket:
        ticket = self.repo.get(ticket_id)
        if ticket is None:
            raise TicketNotFound(ticket_id)
        return ticket

    def _log(self, ticket: Ticket, event: ClassificationEvent) -> None:
        self.repo.log_event(ticket.id, event)
        log.info(json.dumps({"ticket_id": ticket.id, **event.model_dump(mode="json")}))

    @staticmethod
    def _apply_status(ticket: Ticket, new_status: Status) -> None:
        """Keep resolved_at consistent with the status."""
        if new_status in TERMINAL and ticket.resolved_at is None:
            ticket.resolved_at = utcnow()
        elif new_status not in TERMINAL:
            ticket.resolved_at = None  # re-opened
        ticket.status = new_status

    # ------------------------------------------------------------ CRUD
    def create(self, data: TicketCreate, auto_classify: bool = False, trigger: str = "on_create") -> Ticket:
        payload = data.model_dump(exclude={"category", "priority", "status"})
        ticket = Ticket(**payload, category=data.category or Category.OTHER, priority=data.priority or Priority.MEDIUM)
        self._apply_status(ticket, data.status)

        if auto_classify:
            result = classify(ticket.subject, ticket.description)
            ticket.classification = result
            explicit = data.category is not None or data.priority is not None
            # Values sent explicitly by the client win over the classifier (a manual override).
            ticket.category = data.category or result.category
            ticket.priority = data.priority or result.priority
            ticket.manual_override = explicit
            self.repo.add(ticket)
            self._log(ticket, ClassificationEvent(
                trigger=trigger, category=result.category, priority=result.priority,
                confidence=result.confidence, keywords_found=result.keywords_found,
                applied=not explicit,
                note="client-supplied category/priority kept" if explicit else None,
            ))
            return ticket
        return self.repo.add(ticket)

    def get(self, ticket_id: str) -> Ticket:
        return self._get(ticket_id)

    def update(self, ticket_id: str, data: TicketUpdate) -> Ticket:
        ticket = self._get(ticket_id)
        changes = data.model_dump(exclude_unset=True)
        for key in ("customer_id", "customer_email", "customer_name", "subject", "description", "tags", "metadata"):
            if key in changes and changes[key] is not None:
                setattr(ticket, key, getattr(data, key))
        if "assigned_to" in changes:  # null unassigns
            ticket.assigned_to = data.assigned_to

        prev_cat, prev_prio = ticket.category, ticket.priority
        new_cat = data.category if data.category is not None else prev_cat
        new_prio = data.priority if data.priority is not None else prev_prio
        if (new_cat, new_prio) != (prev_cat, prev_prio):
            ticket.category, ticket.priority = new_cat, new_prio
            ticket.manual_override = True
            self._log(ticket, ClassificationEvent(
                trigger="manual_override", category=new_cat, priority=new_prio, applied=True,
                previous_category=prev_cat, previous_priority=prev_prio,
                note="category/priority changed by an agent",
            ))
        if data.status is not None:
            self._apply_status(ticket, data.status)

        ticket.updated_at = utcnow()
        return self.repo.save(ticket)

    def delete(self, ticket_id: str) -> None:
        if not self.repo.delete(ticket_id):
            raise TicketNotFound(ticket_id)

    # ------------------------------------------------------------ classification
    def auto_classify(self, ticket_id: str, force: bool = False) -> ClassifyResponse:
        ticket = self._get(ticket_id)
        result = classify(ticket.subject, ticket.description)
        apply = force or not ticket.manual_override
        prev_cat, prev_prio = ticket.category, ticket.priority
        ticket.classification = result
        if apply:
            ticket.category, ticket.priority = result.category, result.priority
            ticket.manual_override = False
        ticket.updated_at = utcnow()
        self.repo.save(ticket)
        self._log(ticket, ClassificationEvent(
            trigger="auto_classify", category=result.category, priority=result.priority,
            confidence=result.confidence, keywords_found=result.keywords_found, applied=apply,
            previous_category=prev_cat, previous_priority=prev_prio,
            note=None if apply else "manual override kept; pass force=true to replace it",
        ))
        return ClassifyResponse(ticket_id=ticket.id, applied=apply, ticket=ticket, **result.model_dump(
            include={"category", "priority", "confidence", "category_confidence",
                     "priority_confidence", "reasoning", "keywords_found"}))

    def history(self, ticket_id: str) -> list[ClassificationEvent]:
        self._get(ticket_id)
        return self.repo.history(ticket_id)

    # ------------------------------------------------------------ import
    def import_file(self, content: bytes, filename: str | None, content_type: str | None,
                    auto_classify: bool = False) -> ImportSummary:
        fmt, records = parse_file(content, filename, content_type)
        created: list[str] = []
        errors: list[ImportRecordError] = []
        for i, rec in enumerate(records, start=1):
            if rec.errors:
                errors.append(ImportRecordError(record=i, line=rec.line, errors=rec.errors))
                continue
            try:
                data = TicketCreate.model_validate(rec.data)
            except ValidationError as exc:
                errors.append(ImportRecordError(record=i, line=rec.line, errors=format_validation_errors(exc)))
                continue
            created.append(self.create(data, auto_classify=auto_classify, trigger="on_import").id)
        return ImportSummary(format=fmt, total=len(records), successful=len(created),
                             failed=len(errors), created_ids=created, errors=errors)
