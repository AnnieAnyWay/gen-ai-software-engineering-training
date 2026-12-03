from concurrent.futures import ThreadPoolExecutor

from tests.conftest import upload, valid_payload


def test_full_ticket_lifecycle(client):
    t = client.post("/tickets", params={"auto_classify": True},
                    json=valid_payload(subject="Charged twice", description="I was double charged, refund asap please.")).json()
    assert t["category"] == "billing_question" and t["priority"] == "high"
    tid = t["id"]
    client.put(f"/tickets/{tid}", json={"status": "in_progress", "assigned_to": "agent.kim"})
    client.put(f"/tickets/{tid}", json={"status": "waiting_customer"})
    done = client.put(f"/tickets/{tid}", json={"status": "resolved"}).json()
    assert done["resolved_at"] and done["assigned_to"] == "agent.kim"
    closed = client.put(f"/tickets/{tid}", json={"status": "closed"}).json()
    assert closed["resolved_at"] == done["resolved_at"]  # stays at first resolution
    assert client.delete(f"/tickets/{tid}").status_code == 204


def test_bulk_import_with_auto_classification(client, fixtures):
    body = upload(client, fixtures / "sample_tickets.csv", auto_classify=True).json()
    assert body["successful"] == 50
    stats = client.get("/stats").json()
    assert stats["classified"] == 50
    assert sum(1 for v in stats["by_category"].values() if v) >= 5
    one = client.get(f"/tickets/{body['created_ids'][0]}/classification-history").json()
    assert one[0]["trigger"] == "on_import" and one[0]["applied"] is True


def test_concurrent_creates_and_reads(client):
    def create(i):
        return client.post("/tickets", params={"auto_classify": True},
                           json=valid_payload(customer_id=f"C-{i}")).status_code

    with ThreadPoolExecutor(max_workers=25) as pool:
        codes = list(pool.map(create, range(50)))
    assert codes == [201] * 50
    with ThreadPoolExecutor(max_workers=25) as pool:
        reads = list(pool.map(lambda _: client.get("/tickets").status_code, range(25)))
    assert reads == [200] * 25
    assert client.get("/health").json()["tickets"] == 50


def test_combined_category_and_priority_filter(client, fixtures):
    upload(client, fixtures / "sample_tickets.json", auto_classify=True)
    upload(client, fixtures / "sample_tickets.xml", auto_classify=True)
    every = client.get("/tickets", params={"limit": 1000}).json()["items"]
    expected = [t for t in every if t["category"] == "technical_issue" and t["priority"] in ("urgent", "high")]
    r = client.get("/tickets", params={"category": "technical_issue", "priority": ["urgent", "high"]}).json()
    assert r["total"] == len(expected) > 0
    assert all(t["category"] == "technical_issue" and t["priority"] in ("urgent", "high") for t in r["items"])


def test_import_format_detection_and_size_limit(client, fixtures):
    data = (fixtures / "sample_tickets.json").read_bytes()
    r = client.post("/tickets/import", files={"file": ("upload.bin", data, "application/octet-stream")})
    assert r.json()["format"] == "json"
    big = b"a" * (5 * 1024 * 1024 + 1)
    assert client.post("/tickets/import", files={"file": ("big.csv", big)}).status_code == 413
