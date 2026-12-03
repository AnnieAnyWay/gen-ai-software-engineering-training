from app.importers import ImportFileError, parse_csv
import pytest

from tests.conftest import upload


def test_import_sample_csv(client, fixtures):
    r = upload(client, fixtures / "sample_tickets.csv")
    body = r.json()
    assert r.status_code == 200 and body["format"] == "csv"
    assert body["total"] == 50 and body["successful"] == 50 and body["failed"] == 0


def test_csv_tags_and_metadata_columns(client):
    csv = ("customer_id,customer_email,customer_name,subject,description,tags,metadata_source,metadata_device_type\n"
           "C1,a@example.com,Ann,Hello,Long enough description,vip;eu,chat,mobile\n")
    r = client.post("/tickets/import", files={"file": ("t.csv", csv)})
    tid = r.json()["created_ids"][0]
    t = client.get(f"/tickets/{tid}").json()
    assert t["tags"] == ["vip", "eu"]
    assert t["metadata"]["source"] == "chat" and t["metadata"]["device_type"] == "mobile"


def test_csv_partial_failure_reports_lines(client, fixtures):
    body = upload(client, fixtures / "invalid_tickets.csv").json()
    assert body["total"] == 6 and body["successful"] == 3 and body["failed"] == 3
    assert [e["line"] for e in body["errors"]] == [5, 6, 7]
    fields = {d["field"] for e in body["errors"] for d in e["errors"]}
    assert {"customer_email", "subject", "description", "status"} <= fields


def test_csv_extra_values_and_blank_lines():
    content = (b"customer_id,subject\n"
               b"C1,Hi,EXTRA\n"
               b"\n"
               b",\n"
               b"C2,Ok\n")
    recs = parse_csv(content)
    assert len(recs) == 2
    assert recs[0].errors and recs[0].errors[0]["field"] == "row"


def test_malformed_csv_returns_400(client, fixtures):
    r = upload(client, fixtures / "malformed.csv")
    assert r.status_code == 400 and "Malformed CSV" in r.json()["error"]


@pytest.mark.parametrize("content,msg", [
    (b"", "empty"),
    (b"foo,bar\n1,2\n", "ticket columns"),
    (b"customer_id,subject\n", "no data rows"),
    (b"\xff\xfe bad", "UTF-8"),
])
def test_csv_unreadable_files(content, msg):
    with pytest.raises(ImportFileError, match=msg):
        parse_csv(content)
