"""Integration tests for FastAPI endpoints (no real video/audio files)."""

import pytest
from fastapi.testclient import TestClient
from livecut.api.app import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_get_nonexistent_job(client):
    r = client.get("/api/jobs/does-not-exist")
    assert r.status_code == 404


def test_delete_nonexistent_job(client):
    r = client.delete("/api/jobs/does-not-exist")
    assert r.status_code == 404


def test_create_job_missing_files(client):
    """POST without files should return 422."""
    r = client.post("/api/jobs", data={})
    assert r.status_code == 422
