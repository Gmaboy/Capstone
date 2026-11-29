import sys

import pytest

from tests.test_validated_data import HOUSEHOLD_LOGIN, _client

BASE = {
    "appliance_name": "Aircon", "category_id": 1, "power_rating_watts": 1100,
    "quantity": 1, "avg_daily_usage_hours": 6, "source_of_info": "manual_estimate",
}


@pytest.fixture
def household(tmp_path, monkeypatch):
    try:
        yield _client(monkeypatch, tmp_path / "s.db", HOUSEHOLD_LOGIN)
    finally:
        sys.modules.pop("app", None)


def test_source_link_is_optional(household):
    r = household.post("/api/appliances", json=BASE)
    assert r.status_code == 201
    assert r.json["appliance"]["source_url"] is None


def test_source_link_is_saved_and_kept_on_edit_without_it(household):
    url = "https://www.example.com/aircon-1hp-specs"
    r = household.post("/api/appliances", json={**BASE, "source_url": url})
    assert r.status_code == 201 and r.json["appliance"]["source_url"] == url
    aid = r.json["appliance"]["appliance_id"]
    edited = household.patch(f"/api/appliances/{aid}", json={**BASE, "quantity": 2})
    assert edited.status_code == 200 and edited.json["appliance"]["source_url"] == url
    cleared = household.patch(f"/api/appliances/{aid}", json={**BASE, "source_url": ""})
    assert cleared.json["appliance"]["source_url"] is None


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "ftp://x.com/a", "not a link", "https://" + "a" * 600])
def test_source_link_must_be_a_web_address(household, bad):
    r = household.post("/api/appliances", json={**BASE, "source_url": bad})
    assert r.status_code == 400
    assert "link" in r.json["error"].lower()
