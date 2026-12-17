"""SmartLife OS Flask Application Factory and WSGI Entrypoint."""
from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_login import current_user

from config import Config
from database import csrf, db, login_manager, migrate
from database.seed import seed_initial_data
from models.growth import Notification
from models.user import User
from routes import register_blueprints
from services.date_utils import get_local_date_str

load_dotenv()

logger = logging.getLogger(__name__)


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except Exception:
            return None

    register_blueprints(app)

    with app.app_context():
        import models  # noqa: F401
        db.create_all()
        seed_initial_data()

    @app.context_processor
    def inject_globals() -> dict:
        theme = "light"
        unread_count = 0
        local_today = get_local_date_str()
        if current_user.is_authenticated:
            local_today = get_local_date_str(current_user)
            if current_user.preferences:
                theme = current_user.preferences.theme or "light"
            unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        return {
            "current_theme": theme,
            "unread_notifications_count": unread_count,
            "local_today": local_today,
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Resource not found"}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(err):
        logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Internal server error"}), 500
        return render_template("errors/500.html"), 500

    # Local-only APScheduler for periodic reminder checks (disabled on serverless Vercel)
    if app.config.get("ENABLE_SCHEDULER") and not app.config.get("TESTING"):
        _start_background_scheduler(app)

    return app


def _start_background_scheduler(app: Flask) -> None:
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from services.date_utils import get_local_time_str
        from services.notification_service import check_due_reminders

        if getattr(app, "_scheduler_started", False):
            return

        scheduler = BackgroundScheduler(daemon=True)

        def _tick():
            with app.app_context():
                for u in User.query.filter_by(is_verified=True).all():
                    check_due_reminders(u.id, get_local_date_str(u), get_local_time_str(u))

        scheduler.add_job(_tick, "interval", minutes=1, id="smartlife_reminders", replace_existing=True)
        scheduler.start()
        app._scheduler_started = True
    except Exception as exc:
        logger.warning("APScheduler skipped: %s", exc)


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_ENV") == "development")
