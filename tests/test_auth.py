"""Authentication, OTP security, password reset, and auth-gating tests."""
from __future__ import annotations

from datetime import timedelta

from database import db
from models.user import OTPVerification, User, utcnow
from services.otp_service import issue_otp, verify_otp


def test_registration_otp_and_login_flow(client, app):
    resp = client.post(
        "/auth/register",
        data={
            "full_name": "Priya Nair",
            "email": "priya@example.com",
            "user_type": "student",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "/auth/verify-email" in resp.location

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        assert user is not None
        assert user.is_verified is False
        assert user.onboarding_completed is False
        # Never store plain-text password
        assert user.password_hash != "Password123!"
        assert user.check_password("Password123!")

        # Extract dev OTP preview from session via client session transaction
        with client.session_transaction() as sess:
            dev_code = sess.get("dev_otp_hint")
        assert dev_code and len(dev_code) == 6

    v_resp = client.post(
        "/auth/verify-email",
        data={"email": "priya@example.com", "otp_code": dev_code},
        follow_redirects=False,
    )
    assert v_resp.status_code == 302
    assert "/onboarding" in v_resp.location

    with app.app_context():
        user = User.query.filter_by(email="priya@example.com").first()
        assert user.is_verified is True

    # Logout and re-login
    client.post("/auth/logout", follow_redirects=True)
    l_resp = client.post(
        "/auth/login",
        data={"email": "priya@example.com", "password": "Password123!"},
        follow_redirects=True,
    )
    assert l_resp.status_code == 200
    assert b"Welcome, Priya Nair!" in l_resp.data


def test_otp_expiry_and_attempt_limits(app, make_user):
    user = make_user(email="otpcheck@example.com", verified=False)
    res = issue_otp(user, purpose="register")
    code = res["dev_preview_code"]

    # Wrong attempts increment counter and lock after max_attempts
    for _ in range(5):
        bad = verify_otp(user.email, "000000", purpose="register")
        assert bad["ok"] is False

    locked = verify_otp(user.email, code, purpose="register")
    assert locked["ok"] is False
    assert "Maximum verification attempts" in locked["error"]

    # Force expire latest OTP
    otp = OTPVerification.query.filter_by(user_id=user.id).order_by(OTPVerification.id.desc()).first()
    otp.attempts = 0
    otp.expires_at = utcnow() - timedelta(minutes=1)
    db.session.commit()
    expired = verify_otp(user.email, code, purpose="register")
    assert expired["ok"] is False
    assert "expired" in expired["error"].lower()


def test_ai_chatbot_strictly_auth_gated(client, make_user):
    # Public login page must NOT render floating AI chatbot widget
    login_page = client.get("/auth/login")
    assert b"slAiFab" not in login_page.data
    assert b"slAiDrawer" not in login_page.data

    # Unauthenticated API call must be blocked
    api_unauth = client.post("/ai/api/chat", json={"message": "Plan my day"})
    assert api_unauth.status_code in (302, 401)

    # Authenticated user sees floating AI chatbot & gets answer
    make_user(email="aiuser@example.com")
    client.post("/auth/login", data={"email": "aiuser@example.com", "password": "SecurePass123!"})
    dash = client.get("/dashboard")
    assert b"slAiFab" in dash.data
    api_auth = client.post("/ai/api/chat", json={"message": "Plan my day"})
    assert api_auth.status_code == 200
    assert api_auth.get_json()["ok"] is True
