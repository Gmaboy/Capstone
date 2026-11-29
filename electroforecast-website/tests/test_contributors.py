import sqlite3
import sys

import pytest

from tests.test_validated_data import ADMIN_LOGIN, HOUSEHOLD_LOGIN, _client


@pytest.fixture
def admin_db(tmp_path, monkeypatch):
    db = tmp_path / "c.db"
    try:
        yield _client(monkeypatch, db, ADMIN_LOGIN), db
    finally:
        sys.modules.pop("app", None)


def test_contributors_requires_login_and_allows_households(client, tmp_path, monkeypatch):
    assert client.get("/api/contributors").status_code == 401
    try:
        c = _client(monkeypatch, tmp_path / "h.db", HOUSEHOLD_LOGIN)
        assert c.get("/api/contributors").status_code == 200
    finally:
        sys.modules.pop("app", None)


def test_contributors_ranked_by_approved_with_short_names(admin_db):
    c, _ = admin_db
    rows = c.get("/api/contributors").json["contributors"]
    # Appliances only. Seed: Juan has 4 appliances (2 approved), Maria 3 (2 approved);
    # ties on approved fall back to more submissions.
    assert [r["name"] for r in rows] == ["Juan D.", "Maria S."]
    assert [(r["rank"], r["submissions"], r["approved"]) for r in rows] == [(1, 4, 2), (2, 3, 2)]
    assert set(rows[0]) == {"rank", "name", "initials", "submissions", "approved", "approval_rate", "joined"}
    assert rows[0]["approval_rate"] == 50.0


def test_monthly_bills_do_not_count(admin_db):
    c, db = admin_db
    before = c.get("/api/contributors").json["contributors"]
    with sqlite3.connect(db) as con:
        con.execute("UPDATE monthly_consumption SET verification_status = 'approved'")
    assert c.get("/api/contributors").json["contributors"] == before


def test_households_without_approved_appliances_are_left_out(admin_db):
    c, db = admin_db
    with sqlite3.connect(db) as con:
        con.execute("UPDATE appliances SET verification_status = 'pending' WHERE household_id = "
                    "(SELECT household_id FROM households h JOIN users u USING(user_id) WHERE u.email = 'maria@electroforecast.local')")
    assert [r["name"] for r in c.get("/api/contributors").json["contributors"]] == ["Juan D."]


def test_contributors_skip_inactive_users(admin_db):
    c, db = admin_db
    with sqlite3.connect(db) as con:
        con.execute("UPDATE users SET status = 'inactive' WHERE email = 'maria@electroforecast.local'")
    rows = c.get("/api/contributors").json["contributors"]
    assert [(r["name"], r["submissions"], r["approved"]) for r in rows] == [("Juan D.", 4, 2)]
