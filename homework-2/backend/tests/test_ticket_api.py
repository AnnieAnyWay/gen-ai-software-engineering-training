from tests.conftest import valid_payload


def test_create_ticket_returns_201_with_location(client):
    r = client.post("/tickets", json=valid_payload())
    assert r.status_code == 201
    body = r.json()
    assert r.headers["location"] == f"/tickets/{body['id']}"
    assert body["status"] == "new" and body["category"] == "other" and body["priority"] == "medium"


def test_create_invalid_returns_400_with_details(client):
    r = client.post("/tickets", json=valid_payload(customer_email="nope", subject=""))
    assert r.status_code == 400
    fields = {d["field"] for d in r.json()["details"]}
    assert {"customer_email", "subject"} <= fields


def test_get_ticket(client, make_ticket):
    t = make_ticket()
    r = client.get(f"/tickets/{t['id']}")
    assert r.status_code == 200 and r.json()["id"] == t["id"]


def test_get_missing_ticket_404(client):
    r = client.get("/tickets/does-not-exist")
    assert r.status_code == 404
    assert "not found" in r.json()["error"]


def test_list_tickets_with_filters(client, make_ticket):
    make_ticket(category="billing_question", priority="high")
    make_ticket(category="bug_report", priority="low")
    r = client.get("/tickets", params={"category": "billing_question"})
    assert r.json()["total"] == 1 and r.json()["items"][0]["category"] == "billing_question"
    assert client.get("/tickets", params={"priority": ["low", "high"]}).json()["total"] == 2


def test_list_search_tag_and_unassigned(client, make_ticket):
    make_ticket(subject="Refund please", tags=["vip"], assigned_to="agent.kim")
    make_ticket(subject="Other thing")
    assert client.get("/tickets", params={"q": "refund"}).json()["total"] == 1
    assert client.get("/tickets", params={"tag": "VIP"}).json()["total"] == 1
    assert client.get("/tickets", params={"assigned_to": ""}).json()["total"] == 1
    assert client.get("/tickets", params={"assigned_to": "AGENT.KIM"}).json()["total"] == 1


def test_list_sort_and_paging(client, make_ticket):
    for p in ("low", "urgent", "medium"):
        make_ticket(priority=p)
    r = client.get("/tickets", params={"sort": "priority", "order": "desc", "limit": 2})
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 2
    assert [t["priority"] for t in body["items"]] == ["urgent", "medium"]
    assert client.get("/tickets", params={"limit": 0}).status_code == 400


def test_update_ticket_sets_resolved_at(client, make_ticket):
    t = make_ticket()
    r = client.put(f"/tickets/{t['id']}", json={"status": "resolved", "assigned_to": "agent.kim"})
    assert r.status_code == 200
    assert r.json()["resolved_at"] is not None and r.json()["assigned_to"] == "agent.kim"
    reopened = client.put(f"/tickets/{t['id']}", json={"status": "in_progress", "assigned_to": None}).json()
    assert reopened["resolved_at"] is None and reopened["assigned_to"] is None


def test_update_missing_and_invalid(client, make_ticket):
    assert client.put("/tickets/nope", json={"status": "closed"}).status_code == 404
    t = make_ticket()
    assert client.put(f"/tickets/{t['id']}", json={"priority": "whenever"}).status_code == 400


def test_delete_ticket(client, make_ticket):
    t = make_ticket()
    assert client.delete(f"/tickets/{t['id']}").status_code == 204
    assert client.get(f"/tickets/{t['id']}").status_code == 404
    assert client.delete(f"/tickets/{t['id']}").status_code == 404


def test_auto_classify_endpoint_and_history(client, make_ticket):
    t = make_ticket()
    r = client.post(f"/tickets/{t['id']}/auto-classify")
    assert r.status_code == 200
    body = r.json()
    assert body["category"] == "account_access" and body["applied"] is True
    assert 0 <= body["confidence"] <= 1 and body["reasoning"] and body["keywords_found"]
    hist = client.get(f"/tickets/{t['id']}/classification-history").json()
    assert hist[-1]["trigger"] == "auto_classify"
    assert client.post("/tickets/nope/auto-classify").status_code == 404
    assert client.get("/tickets/nope/classification-history").status_code == 404


def test_stats_and_health(client, make_ticket):
    make_ticket(auto_classify=True)
    make_ticket(status="closed")
    stats = client.get("/stats").json()
    assert stats["total"] == 2 and stats["open"] == 1 and stats["classified"] == 1
    assert stats["by_status"]["closed"] == 1 and stats["avg_confidence"] is not None
    assert client.get("/health").json() == {"status": "ok", "tickets": 2}
