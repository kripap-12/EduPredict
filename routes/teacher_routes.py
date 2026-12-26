"""Teacher/Admin Dashboard, Student CRUD, and Dataset/Model Training routes."""

import os
from flask import Blueprint, jsonify, render_template, request, session
from werkzeug.utils import secure_filename

from config import (
    PERFORMANCE_CATEGORIES_INPUT,
    PROJECT_INFO,
    SYNTHETIC_DATASET_PATH,
    UPLOADS_DIR,
    VALIDATION_BOUNDS,
)
from database.db import (
    create_academic_record,
    create_prediction,
    delete_student,
    get_latest_model_run,
    get_student_summary,
    get_teacher_analytics,
    update_student_record,
    upsert_student,
)
from ml.learning_gap import analyze_learning_gaps
from ml.predictor import clear_model_cache, get_model_metadata, predict_student_outcome
from ml.preprocessing import inspect_csv, validate_student_inputs
from ml.recommender import generate_recommendations
from ml.train_models import train_and_evaluate
from routes.auth_routes import login_required

teacher_bp = Blueprint("teacher", __name__)


@teacher_bp.route("/teacher")
@login_required(role="teacher")
def dashboard():
    """Render the Teacher/Admin Monitoring & Dataset Management dashboard."""
    return render_template(
        "teacher_dashboard.html",
        project=PROJECT_INFO,
        user=session["user"],
        model_meta=get_model_metadata(),
        performance_options=PERFORMANCE_CATEGORIES_INPUT,
        bounds=VALIDATION_BOUNDS,
    )


@teacher_bp.route("/api/teacher/overview", methods=["GET"])
@login_required(role="teacher")
def api_teacher_overview():
    """Return class analytics, at-risk students, and active ML model metrics."""
    analytics = get_teacher_analytics()
    meta = get_model_metadata()
    latest_run = get_latest_model_run()
    return jsonify(
        {
            "analytics": analytics,
            "model_metadata": meta,
            "latest_model_run": latest_run,
        }
    )


@teacher_bp.route("/api/teacher/student/<student_id>", methods=["GET"])
@login_required(role="teacher")
def api_teacher_student_detail(student_id: str):
    """Return full academic records, learning gaps, recommendations, and history for one student."""
    summary = get_student_summary(student_id)
    if not summary:
        return jsonify({"error": f"Student '{student_id}' not found."}), 404
    return jsonify({"summary": summary})


@teacher_bp.route("/api/teacher/student", methods=["POST"])
@login_required(role="teacher")
def api_teacher_create_student():
    """Add a new student record from Teacher Dashboard and generate ML prediction."""
    payload = request.get_json(silent=True) or {}
    cleaned, errors = validate_student_inputs(payload, require_identity=True)
    if errors:
        return jsonify({"error": " ".join(errors), "errors": errors}), 400

    feature_inputs = {
        "previous_cgpa": cleaned["previous_cgpa"],
        "attendance_percentage": cleaned["attendance_percentage"],
        "internal_marks": cleaned["internal_marks"],
        "study_hours": cleaned["study_hours"],
        "previous_performance": cleaned["previous_performance"],
    }

    prediction = predict_student_outcome(feature_inputs)
    gaps = analyze_learning_gaps(feature_inputs)
    recommendations = generate_recommendations(
        feature_inputs, baseline_cgpa=prediction["predicted_cgpa"]
    )

    upsert_student(
        student_id=cleaned["student_id"],
        student_name=cleaned["student_name"],
        department=cleaned["department"],
        semester=cleaned["semester"],
    )
    record_id = create_academic_record(
        student_id=cleaned["student_id"],
        previous_cgpa=cleaned["previous_cgpa"],
        attendance_percentage=cleaned["attendance_percentage"],
        internal_marks=cleaned["internal_marks"],
        study_hours=cleaned["study_hours"],
        previous_performance=cleaned["previous_performance"],
    )
    create_prediction(
        student_id=cleaned["student_id"],
        record_id=record_id,
        predicted_cgpa=prediction["predicted_cgpa"],
        performance_category=prediction["performance_category"],
        model_used=prediction["model_used"],
        is_synthetic_model=prediction["is_synthetic"],
        learning_gaps=gaps,
        recommendations=recommendations,
    )

    return jsonify({"success": True, "student_id": cleaned["student_id"], "prediction": prediction})


@teacher_bp.route("/api/teacher/student/<student_id>", methods=["PUT"])
@login_required(role="teacher")
def api_teacher_update_student(student_id: str):
    """Update student profile metadata and optionally record a new academic evaluation."""
    payload = request.get_json(silent=True) or {}
    student_name = str(payload.get("student_name", "")).strip()
    department = str(payload.get("department", "CSE")).strip() or "CSE"
    semester = str(payload.get("semester", "S7")).strip() or "S7"

    if not student_name:
        return jsonify({"error": "Student Name is required."}), 400

    updated = update_student_record(student_id, student_name, department, semester)
    if not updated:
        return jsonify({"error": f"Student '{student_id}' not found."}), 404

    # If academic fields are included, also store a new record & ML prediction
    if any(k in payload for k in ("previous_cgpa", "attendance_percentage", "internal_marks", "study_hours")):
        combined = dict(payload)
        combined["student_id"] = student_id
        combined["student_name"] = student_name
        cleaned, errors = validate_student_inputs(combined, require_identity=True)
        if errors:
            return jsonify({"error": " ".join(errors)}), 400

        feature_inputs = {
            "previous_cgpa": cleaned["previous_cgpa"],
            "attendance_percentage": cleaned["attendance_percentage"],
            "internal_marks": cleaned["internal_marks"],
            "study_hours": cleaned["study_hours"],
            "previous_performance": cleaned["previous_performance"],
        }
        prediction = predict_student_outcome(feature_inputs)
        gaps = analyze_learning_gaps(feature_inputs)
        recommendations = generate_recommendations(
            feature_inputs, baseline_cgpa=prediction["predicted_cgpa"]
        )
        rec_id = create_academic_record(
            student_id=cleaned["student_id"],
            previous_cgpa=cleaned["previous_cgpa"],
            attendance_percentage=cleaned["attendance_percentage"],
            internal_marks=cleaned["internal_marks"],
            study_hours=cleaned["study_hours"],
            previous_performance=cleaned["previous_performance"],
        )
        create_prediction(
            student_id=cleaned["student_id"],
            record_id=rec_id,
            predicted_cgpa=prediction["predicted_cgpa"],
            performance_category=prediction["performance_category"],
            model_used=prediction["model_used"],
            is_synthetic_model=prediction["is_synthetic"],
            learning_gaps=gaps,
            recommendations=recommendations,
        )

    return jsonify({"success": True, "student_id": student_id.upper()})


@teacher_bp.route("/api/teacher/student/<student_id>", methods=["DELETE"])
@login_required(role="teacher")
def api_teacher_delete_student(student_id: str):
    """Delete a student and all associated academic records and predictions."""
    deleted = delete_student(student_id)
    if not deleted:
        return jsonify({"error": f"Student '{student_id}' not found."}), 404
    return jsonify({"success": True, "deleted_student_id": student_id.upper()})


@teacher_bp.route("/api/teacher/dataset/inspect", methods=["POST"])
@login_required(role="teacher")
def api_teacher_inspect_dataset():
    """Accept an uploaded CSV file and return column headers, preview rows, and suggested mapping."""
    if "file" not in request.files:
        return jsonify({"error": "Please select a CSV file to upload."}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "No file selected."}), 400

    filename = secure_filename(file.filename)
    if not filename.lower().endswith(".csv"):
        return jsonify({"error": "Only .csv files are supported."}), 400

    os.makedirs(UPLOADS_DIR, exist_ok=True)
    save_path = os.path.join(UPLOADS_DIR, filename)
    file.save(save_path)

    try:
        info = inspect_csv(save_path)
    except Exception as exc:
        return jsonify({"error": f"Failed to parse CSV file: {exc}"}), 400

    return jsonify({"success": True, "filename": filename, **info})


@teacher_bp.route("/api/teacher/dataset/train", methods=["POST"])
@login_required(role="teacher")
def api_teacher_train_dataset():
    """Train Random Forest & XGBoost on an uploaded CSV using user-specified column mapping."""
    payload = request.get_json(silent=True) or {}
    filename = secure_filename(str(payload.get("filename", "")).strip())
    target_column = str(payload.get("target_column", "")).strip()
    column_mapping = payload.get("column_mapping") or {}

    if not filename:
        return jsonify({"error": "Uploaded dataset filename is required."}), 400
    file_path = os.path.join(UPLOADS_DIR, filename)
    if not os.path.exists(file_path):
        return jsonify({"error": "Uploaded CSV file not found. Please upload again."}), 404

    if not target_column:
        return jsonify({"error": "Please select a target CGPA column."}), 400

    try:
        metadata = train_and_evaluate(
            dataset_path=file_path,
            column_mapping=column_mapping,
            target_column=target_column,
            is_synthetic=False,
            dataset_label=f"Uploaded: {filename}",
            save_to_db=True,
        )
        clear_model_cache()
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Training failed: {exc}"}), 500

    return jsonify({"success": True, "model_metadata": metadata})


@teacher_bp.route("/api/teacher/dataset/reset-demo", methods=["POST"])
@login_required(role="teacher")
def api_teacher_reset_demo_model():
    """Retrain models on the clearly labelled synthetic demonstration dataset."""
    try:
        metadata = train_and_evaluate(
            dataset_path=SYNTHETIC_DATASET_PATH,
            column_mapping=None,
            target_column="future_cgpa",
            is_synthetic=True,
            dataset_label="Synthetic Demonstration Dataset (600 rows)",
            save_to_db=True,
        )
        clear_model_cache()
    except Exception as exc:
        return jsonify({"error": f"Failed to reset demonstration model: {exc}"}), 500

    return jsonify({"success": True, "model_metadata": metadata})
