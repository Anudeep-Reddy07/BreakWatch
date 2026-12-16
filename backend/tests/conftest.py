import os
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["OPENAI_API_KEY"] = ""

from app import database
from app.main import app
from app.services import cache
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(cache, "client", Mock(get=Mock(return_value=None)))
    database.Base.metadata.create_all(engine)
    with TestClient(app) as client:
        yield client
    engine.dispose()
