import sqlite3
import sys
from pathlib import Path

import pytest

from tests.test_validated_data import HOUSEHOLD_LOGIN, _client

ROOT = Path(__file__).resolve().parents[1]
OLD_CHECK = "CHECK (source_of_info IN ('nameplate_label','user_manual','manual_estimate','retailer_specs'))"
BASE = {
    "appliance_name": "Rice Cooker", "category_id": 1, "power_rating_watts": 700,
    "quantity": 1, "avg_daily_usage_hours": 1, "source_of_info": "online_source",
}


@pytest.fixture
def cleanup():
    yield
    sys.modules.pop("app", None)


def test_online_source_requires_a_link(tmp_path, monkeypatch, cleanup):
    c = _client(monkeypatch, tmp_path / "o.db", HOUSEHOLD_LOGIN)
    missing = c.post("/api/appliances", json=BASE)
    assert missing.status_code == 400 and "link" in missing.json["error"].lower()
    url = "https://www.google.com/search?q=rice+cooker+700w"
    linked = c.post("/api/appliances", json={**BASE, "source_url": url})
    assert linked.status_code == 201 and linked.json["appliance"]["source_of_info"] == "online_source"
    assert linked.json["appliance"]["source_url"] == url
    aid = linked.json["appliance"]["appliance_id"]
    # Editing without sending the link keeps the saved one; clearing it is refused.
    kept = c.patch(f"/api/appliances/{aid}", json={**BASE, "quantity": 2})
    assert kept.status_code == 200 and kept.json["appliance"]["source_url"] == url
    assert c.patch(f"/api/appliances/{aid}", json={**BASE, "source_url": ""}).status_code == 400


def test_retailer_specs_also_require_a_link(tmp_path, monkeypatch, cleanup):
    c = _client(monkeypatch, tmp_path / "r.db", HOUSEHOLD_LOGIN)
    retailer = {**BASE, "source_of_info": "retailer_specs"}
    missing = c.post("/api/appliances", json=retailer)
    assert missing.status_code == 400 and "link" in missing.json["error"].lower()
    ok = c.post("/api/appliances", json={**retailer, "source_url": "https://shop.example.com/rice-cooker"})
    assert ok.status_code == 201


def test_manual_estimate_needs_no_link(tmp_path, monkeypatch, cleanup):
    c = _client(monkeypatch, tmp_path / "p.db", HOUSEHOLD_LOGIN)
    assert c.post("/api/appliances", json={**BASE, "source_of_info": "manual_estimate"}).status_code == 201


def test_older_database_is_upgraded_to_accept_online_source(tmp_path, monkeypatch, cleanup):
    schema = (ROOT / "database" / "schema.sqlite.sql").read_text(encoding="utf-8")
    new_check = next(line.strip().rstrip(",") for line in schema.splitlines()
                     if line.strip().startswith("CHECK (source_of_info IN ('nameplate_label'"))
    assert "online_source" in new_check
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as con:
        con.executescript(schema.replace(new_check, OLD_CHECK))
        sql = con.execute("SELECT sql FROM sqlite_master WHERE name='appliances'").fetchone()[0]
        assert "online_source" not in sql
    c = _client(monkeypatch, db, HOUSEHOLD_LOGIN)
    assert c.post("/api/appliances", json={**BASE, "source_url": "https://example.com/rice-cooker"}).status_code == 201
    with sqlite3.connect(db) as con:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        # The rule still rejects made-up values after the upgrade.
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("UPDATE appliances SET source_of_info='made_up'")
