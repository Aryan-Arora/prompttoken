"""Deleting an account removes the stored data and the sign-in, for that person only."""
import uuid

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import shared_savings, usage
from app.main import app

from .test_api_keys_usage_postgres import as_user, db, pytestmark  # noqa: F401 (fixture and skip rule)

RUN = {"kind": "compression", "title": "t", "original_text": "hello", "result": {"compressed": "hi"}}


def person(url):
    with psycopg.connect(url, autocommit=True) as conn:
        user = str(conn.execute('INSERT INTO neon_auth."user" (email) VALUES (%s) RETURNING id',
                                (f"{uuid.uuid4()}@example.com",)).fetchone()[0])
        conn.execute('INSERT INTO neon_auth.session VALUES (%s, %s)', ("token", user))
        conn.execute('INSERT INTO neon_auth.account VALUES (%s, %s)', ("hash", user))
    return user


def rows(url, user):
    with psycopg.connect(url) as conn:
        def count(table, column):
            return conn.execute(f"SELECT count(*) FROM {table} WHERE {column}::text = %s", (user,)).fetchone()[0]
        return {"user": count('neon_auth."user"', "id"), "session": count("neon_auth.session", '"userId"'),
                "password": count("neon_auth.account", '"userId"'), "runs": count("prompt_runs", "user_id"),
                "keys": count("api_keys", "user_id"), "computers": count("shared_computers", "user_id")}


def fill(client, user):
    as_user(user)
    assert client.post("/account/runs", json=RUN).status_code == 201
    assert client.post("/account/api-keys", json={"name": "laptop"}).status_code == 201
    computer = str(uuid.uuid4())
    code = shared_savings.create_code(user)["code"]
    assert client.post("/shared-savings/connect", json={"id": computer, "code": code}).status_code == 204


def test_deleting_an_account_removes_its_sign_in_and_nobody_elses(db):  # noqa: F811
    client = TestClient(app)
    leaving, staying = person(db), person(db)
    for user in (staying, leaving):
        fill(client, user)
    before = rows(db, staying)
    assert set(before.values()) == {1}

    assert client.delete("/account").status_code == 204
    assert set(rows(db, leaving).values()) == {0}
    assert rows(db, staying) == before
    assert client.delete("/account").status_code == 204  # a retry is harmless


@pytest.mark.parametrize("step", [usage, shared_savings])
def test_the_sign_in_stays_when_data_could_not_be_removed(db, monkeypatch, step):  # noqa: F811
    client = TestClient(app)
    user = person(db)
    fill(client, user)

    def broken(_user_id):
        raise HTTPException(status_code=503, detail="Saved work is temporarily unavailable.")

    monkeypatch.setattr(step, "delete_all", broken)
    assert client.delete("/account").status_code == 503
    assert rows(db, user)["user"] == 1
    monkeypatch.undo()
    monkeypatch.setenv("DATABASE_URL", db)
    assert client.delete("/account").status_code == 204
    assert set(rows(db, user).values()) == {0}
