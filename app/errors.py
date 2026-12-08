from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException


def _wants_json() -> bool:
    if request.path.startswith("/api/"):
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return (
        best == "application/json"
        and request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    )


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(400)
    def bad_request(error: HTTPException):
        if _wants_json():
            return jsonify({"error": "bad_request", "message": error.description or "Invalid request."}), 400
        return render_template("errors/404.html", status_code=400, message=error.description), 400

    @app.errorhandler(401)
    def unauthorized(error: HTTPException):
        if _wants_json():
            return jsonify({"error": "unauthorized", "message": "Authentication is required."}), 401
        return render_template("errors/404.html", status_code=401, message="Authentication required."), 401

    @app.errorhandler(404)
    def not_found(error: HTTPException):
        if _wants_json():
            return jsonify({"error": "not_found", "message": "Requested resource was not found."}), 404
        return render_template("errors/404.html", status_code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def payload_too_large(error: HTTPException):
        max_mb = app.config.get("MAX_CONTENT_LENGTH_MB", 5)
        msg = f"Uploaded payload exceeds the {max_mb} MB limit."
        if _wants_json():
            return jsonify({"error": "payload_too_large", "message": msg}), 413
        return render_template("errors/404.html", status_code=413, message=msg), 413

    @app.errorhandler(500)
    def internal_error(error: Exception):
        app.logger.exception("Unhandled internal server error: %s", error)
        if _wants_json():
            return jsonify({"error": "internal_error", "message": "An unexpected server error occurred."}), 500
        return render_template("errors/500.html"), 500
