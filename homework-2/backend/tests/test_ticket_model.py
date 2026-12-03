import pytest
from pydantic import ValidationError

from app.models import Metadata, Source, TicketCreate, TicketUpdate
from tests.conftest import valid_payload


def test_valid_ticket_defaults():
    t = TicketCreate(**valid_payload(metadata={}))
    assert t.status.value == "new" and t.category is None and t.metadata.source is Source.API


def test_invalid_email_rejected():
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(customer_email="bad@"))


@pytest.mark.parametrize("subject", ["", "   ", "x" * 201])
def test_subject_length(subject):
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(subject=subject))


def test_subject_boundaries_ok():
    assert TicketCreate(**valid_payload(subject="x")).subject == "x"
    assert len(TicketCreate(**valid_payload(subject="x" * 200)).subject) == 200


@pytest.mark.parametrize("desc", ["too short", "x" * 2001])
def test_description_length(desc):
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(description=desc))


@pytest.mark.parametrize("field,value", [("category", "spam"), ("priority", "p0"), ("status", "open")])
def test_enum_fields_rejected(field, value):
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(**{field: value}))


def test_metadata_enums_and_extra_fields():
    with pytest.raises(ValidationError):
        Metadata(source="fax")
    with pytest.raises(ValidationError):
        Metadata(device_type="watch")
    with pytest.raises(ValidationError):
        Metadata(os="linux")


def test_tags_normalized():
    t = TicketCreate(**valid_payload(tags=[" VIP ", "vip", "", "Web"]))
    assert t.tags == ["vip", "web"]
    assert TicketCreate(**valid_payload(tags="a;b,c")).tags == ["a", "b", "c"]
    assert TicketCreate(**valid_payload(tags=None)).tags == []


def test_tag_limits():
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(tags=[f"t{i}" for i in range(21)]))
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(tags=["x" * 51]))
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(tags=[1]))


def test_missing_required_and_unknown_fields():
    data = valid_payload()
    del data["customer_name"]
    with pytest.raises(ValidationError):
        TicketCreate(**data)
    with pytest.raises(ValidationError):
        TicketCreate(**valid_payload(unknown="x"))


def test_update_is_partial():
    u = TicketUpdate(status="closed")
    assert u.model_dump(exclude_unset=True) == {"status": u.status}
    assert TicketUpdate(tags=None).tags is None
