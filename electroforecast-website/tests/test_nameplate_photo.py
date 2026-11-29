import io
import sys

import pytest

from tests.test_validated_data import ADMIN_LOGIN, HOUSEHOLD_LOGIN, _client, _import_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
FIELDS = {
    "appliance_name": "Aircon", "category_id": "1", "power_rating_watts": "1100",
    "quantity": "1", "avg_daily_usage_hours": "6",
}


@pytest.fixture
def household(tmp_path, monkeypatch):
    monkeypatch.setenv("ELECTROFORECAST_UPLOADS", str(tmp_path / "uploads" / "bills"))
    try:
        yield _client(monkeypatch, tmp_path / "n.db", HOUSEHOLD_LOGIN)
    finally:
        sys.modules.pop("app", None)


def _post(client, source, photo=None, **extra):
    data = {**FIELDS, "source_of_info": source, **extra}
    if photo is not None:
        data["nameplate_image"] = (io.BytesIO(photo), "label.png")
    return client.post("/api/appliances", data=data, content_type="multipart/form-data")


def test_nameplate_label_requires_a_photo(household):
    r = _post(household, "nameplate_label")
    assert r.status_code == 400 and "nameplate" in r.json["error"].lower()


def test_nameplate_photo_is_saved_and_viewable_by_owner(household):
    r = _post(household, "nameplate_label", PNG)
    assert r.status_code == 201
    item = r.json["appliance"]
    assert item["has_nameplate_image"] == 1
    img = household.get(f"/api/appliances/{item['appliance_id']}/nameplate-image")
    assert img.status_code == 200 and img.data == PNG and img.mimetype == "image/png"


def test_non_image_file_is_rejected(household):
    r = _post(household, "nameplate_label", b"not an image at all")
    assert r.status_code == 400 and "jpg" in r.json["error"].lower()


def test_other_sources_do_not_need_a_photo(household):
    for source in ("retailer_specs", "manual_estimate"):
        r = _post(household, source, source_url="https://shop.example.com/aircon")
        assert r.status_code == 201 and r.json["appliance"]["has_nameplate_image"] == 0


def test_user_manual_is_no_longer_accepted(household):
    r = _post(household, "user_manual")
    assert r.status_code == 400 and "source" in r.json["error"].lower()


def test_editing_keeps_existing_photo_and_switching_source_drops_it(household):
    aid = _post(household, "nameplate_label", PNG).json["appliance"]["appliance_id"]
    kept = household.patch(f"/api/appliances/{aid}", json={**FIELDS, "quantity": "2", "source_of_info": "nameplate_label"})
    assert kept.status_code == 200 and kept.json["appliance"]["has_nameplate_image"] == 1
    switched = household.patch(f"/api/appliances/{aid}", json={**FIELDS, "source_of_info": "retailer_specs",
                                                                "source_url": "https://shop.example.com/aircon"})
    assert switched.status_code == 200 and switched.json["appliance"]["has_nameplate_image"] == 0
    assert household.get(f"/api/appliances/{aid}/nameplate-image").status_code == 404


def test_photo_is_private_to_owner_and_staff(tmp_path, monkeypatch):
    monkeypatch.setenv("ELECTROFORECAST_UPLOADS", str(tmp_path / "uploads" / "bills"))
    db = tmp_path / "p.db"
    try:
        mod = _import_app(monkeypatch, db)
        owner = mod.app.test_client()
        assert owner.post("/api/auth/login", json=HOUSEHOLD_LOGIN).status_code == 200
        aid = _post(owner, "nameplate_label", PNG).json["appliance"]["appliance_id"]
        admin = mod.app.test_client()
        assert admin.post("/api/auth/login", json=ADMIN_LOGIN).status_code == 200
        assert admin.get(f"/api/appliances/{aid}/nameplate-image").status_code == 200
        listed = admin.get("/api/admin/submissions?status=all").json
        rows = listed.get("submissions", listed if isinstance(listed, list) else [])
        assert any(r.get("submission_id") == aid and r.get("has_nameplate_image") == 1 for r in rows)
        anon = mod.app.test_client()
        assert anon.get(f"/api/appliances/{aid}/nameplate-image").status_code == 401
    finally:
        sys.modules.pop("app", None)
