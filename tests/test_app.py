from uuid import uuid4
from pathlib import Path

import pytest
import app


@pytest.fixture
def client(monkeypatch):
    schema = "test_" + uuid4().hex
    with app.connect_db() as db:
        db.execute(f"CREATE SCHEMA {schema}")
    try:
        monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")
        with app.connect_db() as db:
            db.execute(Path("sql/init.sql").read_text())
        yield app.app.test_client()
    finally:
        with app.connect_db() as db:
            db.execute(f"DROP SCHEMA {schema} CASCADE")


payload = dict(group_code="SE-01", submission_key="demo")


@pytest.mark.parametrize("group,valid", [("SE-00", True), ("SE-99", True), ("se-01", False),
                                         ("SE-1", False), ("SE-123", False), (None, False)])
def test_group(client, group, valid):
    result = client.post("/submissions", json=dict(payload, group_code=group))
    assert result.status_code == (201 if valid else 400)
    with app.connect_db() as db:
        assert len(db.execute("SELECT id FROM submissions").fetchall()) == int(valid)


def test_retry(client):
    first = client.post("/submissions", json=payload)
    assert first.status_code == 201
    assert client.get(f"/submissions/{first.json['id']}").json == first.json
    retry = client.post("/submissions", json=payload)
    assert retry.status_code == 200 and retry.json == first.json
    with app.connect_db() as db:
        assert len(db.execute("SELECT id FROM submissions").fetchall()) == 1


def test_confirmation_failure(client, monkeypatch):
    monkeypatch.setenv("FAIL_CONFIRMATION", "1")
    result = client.post("/submissions", json=payload)
    assert result.status_code == 503
    assert client.get("/health").json == {"version": "v2", "status": "ok"}
    assert client.get(f"/submissions/{result.json['id']}").json == dict(payload, id=result.json["id"])


def test_block_build():
    assert 201 == 503
