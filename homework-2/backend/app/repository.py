"""Thread-safe in-memory ticket storage.

The rest of the app only talks to :class:`TicketRepository`, so it could be
replaced with a database-backed implementation without touching the API layer.
"""

from __future__ import annotations

import threading
from collections import Counter
from dataclasses import dataclass

from .models import PRIORITY_RANK, Category, ClassificationEvent, Priority, Source, Status, Ticket

OPEN_STATUSES = {Status.NEW, Status.IN_PROGRESS, Status.WAITING_CUSTOMER}


@dataclass
class TicketFilter:
    category: list[Category] | None = None
    priority: list[Priority] | None = None
    status: list[Status] | None = None
    source: Source | None = None
    assigned_to: str | None = None
    tag: str | None = None
    q: str | None = None

    def matches(self, t: Ticket) -> bool:
        if self.category and t.category not in self.category:
            return False
        if self.priority and t.priority not in self.priority:
            return False
        if self.status and t.status not in self.status:
            return False
        if self.source and t.metadata.source != self.source:
            return False
        if self.assigned_to is not None:
            if self.assigned_to == "":  # explicit "unassigned"
                if t.assigned_to:
                    return False
            elif (t.assigned_to or "").lower() != self.assigned_to.lower():
                return False
        if self.tag and self.tag.lower() not in t.tags:
            return False
        if self.q:
            needle = self.q.lower()
            hay = f"{t.subject}\n{t.description}\n{t.customer_name}\n{t.customer_email}".lower()
            if needle not in hay:
                return False
        return True


SORT_KEYS = {
    "created_at": lambda t: t.created_at,
    "updated_at": lambda t: t.updated_at,
    "priority": lambda t: PRIORITY_RANK[t.priority],
    "subject": lambda t: t.subject.lower(),
}


class TicketRepository:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._tickets: dict[str, Ticket] = {}
        self._history: dict[str, list[ClassificationEvent]] = {}

    # ------------------------------------------------------------ writes
    def add(self, ticket: Ticket) -> Ticket:
        with self._lock:
            self._tickets[ticket.id] = ticket
            self._history.setdefault(ticket.id, [])
            return ticket

    def save(self, ticket: Ticket) -> Ticket:
        with self._lock:
            if ticket.id not in self._tickets:
                raise KeyError(ticket.id)
            self._tickets[ticket.id] = ticket
            return ticket

    def delete(self, ticket_id: str) -> bool:
        with self._lock:
            self._history.pop(ticket_id, None)
            return self._tickets.pop(ticket_id, None) is not None

    def log_event(self, ticket_id: str, event: ClassificationEvent) -> None:
        with self._lock:
            self._history.setdefault(ticket_id, []).append(event)

    def clear(self) -> None:
        with self._lock:
            self._tickets.clear()
            self._history.clear()

    # ------------------------------------------------------------ reads
    def get(self, ticket_id: str) -> Ticket | None:
        with self._lock:
            t = self._tickets.get(ticket_id)
            return t.model_copy(deep=True) if t else None

    def history(self, ticket_id: str) -> list[ClassificationEvent]:
        with self._lock:
            return list(self._history.get(ticket_id, []))

    def list(
        self,
        flt: TicketFilter,
        sort: str = "created_at",
        descending: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[int, list[Ticket]]:
        with self._lock:
            matched = [t for t in self._tickets.values() if flt.matches(t)]
        matched.sort(key=SORT_KEYS[sort], reverse=descending)
        return len(matched), [t.model_copy(deep=True) for t in matched[offset: offset + limit]]

    def count(self) -> int:
        with self._lock:
            return len(self._tickets)

    def stats(self) -> dict:
        with self._lock:
            tickets = list(self._tickets.values())
        confidences = [t.classification.confidence for t in tickets if t.classification]
        return {
            "total": len(tickets),
            "open": sum(t.status in OPEN_STATUSES for t in tickets),
            "unassigned": sum(not t.assigned_to and t.status in OPEN_STATUSES for t in tickets),
            "by_category": {c.value: 0 for c in Category} | dict(Counter(t.category.value for t in tickets)),
            "by_priority": {p.value: 0 for p in Priority} | dict(Counter(t.priority.value for t in tickets)),
            "by_status": {s.value: 0 for s in Status} | dict(Counter(t.status.value for t in tickets)),
            "by_source": {s.value: 0 for s in Source} | dict(Counter(t.metadata.source.value for t in tickets)),
            "classified": len(confidences),
            "manual_overrides": sum(t.manual_override for t in tickets),
            "avg_confidence": round(sum(confidences) / len(confidences), 2) if confidences else None,
        }
