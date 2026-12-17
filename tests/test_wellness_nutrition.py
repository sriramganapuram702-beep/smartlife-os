"""Meals, nutrition, water, exercise, and cross-module persistence tests."""
from __future__ import annotations

from models.wellness import ExerciseLog, MealLog, WaterLog
from tests.conftest import login_as


def test_meals_water_exercise_and_cross_module_isolation(client, app, make_user):
    user = make_user(email="wellness@example.com")
    login_as(client, user.email)

    # Log a meal with optional macros + fruits/veggies
    resp = client.post(
        "/meals/add",
        data={
            "log_date": "2026-12-17",
            "log_time": "08:30",
            "meal_category": "breakfast",
            "food_name": "Oatmeal & Fruit Bowl",
            "calories": "340",
            "protein_g": "12",
            "carbs_g": "52",
            "fat_g": "8",
            "fruits_servings": "1",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Oatmeal &amp; Fruit Bowl" in resp.data

    meal = MealLog.query.filter_by(user_id=user.id, log_date="2026-12-17").first()
    assert meal is not None
    assert meal.calories == 340.0

    # Critical Requirement: Logging water or exercise MUST NOT overwrite or erase meals!
    w_resp = client.post("/water/add", json={"amount_ml": 500, "log_date": "2026-12-17"})
    assert w_resp.status_code == 200
    assert w_resp.get_json()["water_total_ml"] == 500

    ex_resp = client.post(
        "/exercise/add",
        data={"log_date": "2026-12-17", "activity_type": "Running", "duration_minutes": "35", "distance_km": "5.0"},
        follow_redirects=True,
    )
    assert ex_resp.status_code == 200

    # Verify meal log is still intact!
    assert MealLog.query.filter_by(user_id=user.id, log_date="2026-12-17").count() == 1
    assert WaterLog.query.filter_by(user_id=user.id, log_date="2026-12-17").count() == 1
    assert ExerciseLog.query.filter_by(user_id=user.id, log_date="2026-12-17").first().duration_minutes == 35
