from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.main
from app.main import create_app


def test_home_page_responds(tmp_path):
    app = create_app(tmp_path / "gym-test.db")
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert "Gym Tracker" in response.text


def test_create_app_without_arguments_uses_default_path(tmp_path, monkeypatch):
    default_db = tmp_path / "default.db"
    monkeypatch.setattr(app.main, "DEFAULT_DB_PATH", default_db)

    initialized_paths = []
    monkeypatch.setattr(app.main.db, "init_db", initialized_paths.append)

    application = create_app()

    assert isinstance(application, FastAPI)
    assert initialized_paths == [default_db]
