import json

import pytest

from app.importers import ImportFileError, parse_json
from tests.conftest import upload, valid_payload


def test_import_sample_json(client, fixtures):
    body = upload(client, fixtures / "sample_tickets.json").json()
    assert body["format"] == "json" and body["total"] == 20 and body["successful"] == 20


def test_json_wrapped_object_and_single_ticket(client):
    wrapped = json.dumps({"tickets": [valid_payload(), valid_payload()]})
    assert client.post("/tickets/import", files={"file": ("a.json", wrapped)}).json()["successful"] == 2
    single = json.dumps(valid_payload())
    assert client.post("/tickets/import", files={"file": ("b.json", single)}).json()["successful"] == 1


def test_json_partial_failure(client, fixtures):
    body = upload(client, fixtures / "invalid_tickets.json").json()
    assert body["successful"] == 3 and body["failed"] == 3
    assert [e["record"] for e in body["errors"]] == [4, 5, 6]


def test_json_non_object_records():
    recs = parse_json(b'[1, "x", {"subject": "ok"}]')
    assert [bool(r.errors) for r in recs] == [True, True, False]


def test_malformed_json_returns_400(client, fixtures):
    r = upload(client, fixtures / "malformed.json")
    assert r.status_code == 400 and "Invalid JSON at line" in r.json()["error"]


@pytest.mark.parametrize("content,msg", [(b"", "empty"), (b"[]", "no tickets"), (b'"str"', "array")])
def test_json_structure_errors(content, msg):
    with pytest.raises(ImportFileError, match=msg):
        parse_json(content)
