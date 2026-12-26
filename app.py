"""Main Flask application entry point for EDUPREDICT."""

import os
from flask import Flask, jsonify, request

from config import SECRET_KEY, SYNTHETIC_DATASET_PATH
from database.init_db import initialize_database
from ml.predictor import is_model_available
from ml.train_models import train_and_evaluate
from routes.auth_routes import auth_bp
from routes.student_routes import student_bp
from routes.teacher_routes import teacher_bp


def create_app() -> Flask:
    """Create, configure, and initialize the EDUPREDICT Flask application."""
    app = Flask(__name__)
    app.secret_key = SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB CSV upload limit

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Requested API endpoint was not found."}), 404
        return ("Page not found", 404)

    @app.errorhandler(500)
    def internal_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return ("Internal server error", 500)

    # Ensure trained ML model and SQLite database exist on first startup
    if not is_model_available():
        train_and_evaluate(
            dataset_path=SYNTHETIC_DATASET_PATH,
            is_synthetic=True,
            dataset_label="Synthetic Demonstration Dataset (600 rows)",
            save_to_db=True,
        )
    initialize_database()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
