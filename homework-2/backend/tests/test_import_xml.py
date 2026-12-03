import pytest

from app.importers import ImportFileError, parse_xml
from tests.conftest import upload


def test_import_sample_xml(client, fixtures):
    body = upload(client, fixtures / "sample_tickets.xml").json()
    assert body["format"] == "xml" and body["total"] == 30 and body["successful"] == 30


def test_xml_nested_tags_metadata_and_single_root():
    xml = (b"<ticket><customer_id>C1</customer_id><tags><tag>vip</tag><tag> </tag></tags>"
           b"<metadata><source>email</source><browser></browser></metadata></ticket>")
    rec = parse_xml(xml)[0].data
    assert rec["tags"] == ["vip"] and rec["metadata"] == {"source": "email"}
    flat = parse_xml(b"<tickets><ticket><tags>a;b</tags></ticket></tickets>")[0].data
    assert flat["tags"] == ["a", "b"]


def test_xml_partial_failure(client, fixtures):
    body = upload(client, fixtures / "invalid_tickets.xml").json()
    assert body["successful"] == 3 and body["failed"] == 3


def test_xxe_is_rejected(client, fixtures):
    r = upload(client, fixtures / "xxe_attack.xml")
    assert r.status_code == 400 and "Unsafe XML" in r.json()["error"]


@pytest.mark.parametrize("content,msg", [
    (b"<tickets><ticket><subject>Oops</ticket></tickets>", "Invalid XML at line"),
    (b"", "empty"),
    (b"<tickets><item/></tickets>", "<ticket>"),
])
def test_xml_unreadable(content, msg):
    with pytest.raises(ImportFileError, match=msg):
        parse_xml(content)
