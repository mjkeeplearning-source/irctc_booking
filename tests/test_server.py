"""Tests for FastAPI server routes."""

import json
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def reset_state():
    from server import state
    state.is_running = False
    state.status = "idle"
    yield
    state.is_running = False
    state.status = "idle"


def test_get_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ticket = {
        "FROM": "NDLS", "TO": "BCT", "DATE": "10/04/2026",
        "Train_Number": "12951", "Class": "3A", "Quota": "GENERAL",
        "Passenger_Details": [],
    }
    (tmp_path / "ticket.json").write_text(json.dumps(ticket))

    from server import app
    client = TestClient(app)
    response = client.get("/config")
    assert response.status_code == 200
    assert response.json()["FROM"] == "NDLS"
    assert response.json()["Train_Number"] == "12951"


def test_post_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ticket.json").write_text("{}")

    from server import app
    client = TestClient(app)
    payload = {
        "FROM": "NDLS", "TO": "BCT", "DATE": "10/04/2026",
        "Train_Number": "12951", "Class": "3A", "Quota": "GENERAL",
        "Passenger_Details": [
            {"Name": "Test User", "Age": 30, "Gender": "Male", "Berth_Preference": "Lower"}
        ],
    }
    response = client.post("/config", json=payload)
    assert response.status_code == 200
    saved = json.loads((tmp_path / "ticket.json").read_text())
    assert saved["FROM"] == "NDLS"
    assert saved["Passenger_Details"][0]["Name"] == "Test User"


def test_start_returns_409_when_running():
    from server import app, state
    state.is_running = True
    client = TestClient(app)
    response = client.post("/start")
    assert response.status_code == 409
