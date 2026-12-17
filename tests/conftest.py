"""Shared Pytest fixtures for SmartLife OS."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from app import create_app
from config import TestingConfig
from database import db as _db
from models.user import User
from services.date_utils import ensure_user_defaults


@pytest.fixture
def app():
    application = create_app(TestingConfig)
    with application.app_context():
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    def _create(
        email: str = "alice@example.com",
        full_name: str = "Alice Kumar",
        password: str = "SecurePass123!",
        user_type: str = "student",
        verified: bool = True,
        onboarded: bool = True,
    ) -> User:
        u = User(
            full_name=full_name,
            email=email,
            user_type=user_type,
            is_verified=verified,
            onboarding_completed=onboarded,
        )
        u.set_password(password)
        _db.session.add(u)
        _db.session.commit()
        ensure_user_defaults(u)
        return u

    return _create


def login_as(client, email: str, password: str = "SecurePass123!"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password, "remember": "on"},
        follow_redirects=True,
    )
