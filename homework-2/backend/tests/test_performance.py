import time

from app.classifier import classify
from tests.conftest import upload, valid_payload


def _timed(fn):
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def test_classifier_throughput():
    # 1000 classifications well under a second
    assert _timed(lambda: [classify("Login", "password reset link fails with error") for _ in range(1000)]) < 1.0


def test_create_100_tickets_fast(client):
    assert _timed(lambda: [client.post("/tickets", json=valid_payload()) for _ in range(100)]) < 3.0


def test_import_50_csv_tickets_fast(client, fixtures):
    assert _timed(lambda: upload(client, fixtures / "sample_tickets.csv", auto_classify=True)) < 1.0


def test_list_with_1000_tickets_fast(client):
    from app.models import Ticket
    repo = client.app.state.service.repo
    for i in range(1000):
        repo.add(Ticket(customer_id=str(i), customer_email="a@example.com", customer_name="A",
                        subject=f"S{i}", description="d" * 20))
    assert _timed(lambda: client.get("/tickets", params={"limit": 1000, "sort": "priority"})) < 1.0


def test_stats_with_many_tickets_fast(client, fixtures):
    for _ in range(5):
        upload(client, fixtures / "sample_tickets.csv", auto_classify=True)
    assert _timed(lambda: [client.get("/stats") for _ in range(50)]) < 1.0
