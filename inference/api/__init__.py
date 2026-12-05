"""API 蓝图注册（legacy / health / v1 / manage / internal / admin）。"""
from __future__ import annotations

from typing import Any

from .admin import admin_bp
from .health import health_bp
from .internal import internal_bp
from .legacy import legacy_bp
from .manage import manage_bp
from .v1 import v1_bp


def register_blueprints(app: Any) -> None:
    app.register_blueprint(legacy_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(v1_bp)
    app.register_blueprint(manage_bp)
    app.register_blueprint(internal_bp)
    app.register_blueprint(admin_bp)


__all__ = ["register_blueprints"]
