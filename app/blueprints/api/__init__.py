# Import sub-modules so all @api_bp.route decorators bind cleanly
from app.blueprints.api import analyze, history, metrics  # noqa: F401
from app.blueprints.api.analyze import api_bp

__all__ = ["api_bp"]
