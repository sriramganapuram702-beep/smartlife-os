"""Profile persistence, Dual-Tier sync hydration, global search, export, and account deletion tests."""
from __future__ import annotations

from models.user import User
from tests.conftest import login_as


def test_profile_edit_persistence_and_dual_tier_sync(client, app, make_user):
    user = make_user(email="sync@example.com")
    login_as(client, user.email)

    # Update daily targets permanently in Settings
    client.post(
        "/settings/",
        data={
            "action": "profile",
            "full_name": "Updated Name",
            "user_type": "general",
            "timezone_name": "Asia/Kolkata",
            "daily_calorie_target": "2450",
            "daily_protein_target": "110",
            "daily_water_target_ml": "3200",
            "daily_exercise_target_minutes": "45",
            "daily_sleep_target_hours": "7.5",
            "daily_study_target_hours": "2.0",
        },
        follow_redirects=True,
    )

    # Save snapshot patch & hydrate
    client.post("/api/sync/state", json={"patch": {"last_tab": "meals", "water_streak": 4}})
    hydrate = client.get("/api/sync/hydrate?date=2026-12-17").get_json()
    assert hydrate["ok"] is True
    assert hydrate["profile"]["full_name"] == "Updated Name"
    assert hydrate["profile"]["daily_calorie_target"] == 2450
    assert hydrate["profile"]["daily_water_target_ml"] == 3200
    assert hydrate["snapshot"]["last_tab"] == "meals"


def test_exports_and_account_deletion(client, app, make_user):
    user = make_user(email="delete_me@example.com")
    login_as(client, user.email)

    client.post(
        "/meals/add",
        data={"log_date": "2026-12-17", "meal_category": "lunch", "food_name": "Brown Rice Bowl", "calories": "410"},
    )

    j_resp = client.get("/settings/export/json")
    assert j_resp.status_code == 200
    assert b"delete_me@example.com" in j_resp.data
    assert b"Brown Rice Bowl" in j_resp.data

    c_resp = client.get("/settings/export/csv")
    assert c_resp.status_code == 200
    assert b"Module,Date,Title/Item" in c_resp.data

    del_resp = client.post(
        "/settings/delete-account",
        data={"confirm_email": "delete_me@example.com"},
        follow_redirects=False,
    )
    assert del_resp.status_code == 302
    assert User.query.filter_by(email="delete_me@example.com").first() is None
