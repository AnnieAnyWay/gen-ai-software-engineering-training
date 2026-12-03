from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

FIXTURES = Path(__file__).parent / "fixtures"


def valid_payload(**overrides) -> dict:
    data = {
        "customer_id": "C-1",
        "customer_email": "jane@example.com",
        "customer_name": "Jane Doe",
        "subject": "Cannot log in",
        "description": "I forgot my password and the reset link does not arrive.",
        "tags": ["web"],
        "metadata": {"source": "web_form", "browser": "Chrome", "device_type": "desktop"},
    }
    data.update(overrides)
    return data


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture
def make_ticket(client):
    def _make(auto_classify: bool = False, **overrides) -> dict:
        r = client.post("/tickets", params={"auto_classify": auto_classify}, json=valid_payload(**overrides))
        assert r.status_code == 201, r.text
        return r.json()
    return _make


def upload(client, path: Path, auto_classify: bool = False, name: str | None = None):
    with path.open("rb") as f:
        return client.post("/tickets/import", params={"auto_classify": auto_classify},
                           files={"file": (name or path.name, f.read())})
