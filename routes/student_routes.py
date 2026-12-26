"""Student Portal, Prediction, Learning Gaps, Recommendations, and Simulator routes."""

from flask import Blueprint, jsonify, render_template, request, session

from config import PERFORMANCE_CATEGORIES_INPUT, PROJECT_INFO, VALIDATION_BOUNDS
from database.db import (
    create_academic_record,
    create_prediction,
    create_simulation,
    get_student_summary,
    upsert_student,
)
from ml.learning_gap import analyze_learning_gaps
from ml.predictor import get_model_metadata, predict_student_outcome
from ml.preprocessing import validate_student_inputs
from ml.recommender import generate_recommendations
from ml.simulator import run_what_if_simulation
from routes.auth_routes import login_required

student_bp = Blueprint("student", __name__)


@student_bp.route("/student")
@login_required()
def dashboard():
    """Render the Student Portal & Analytics dashboard."""
    user = session["user"]
    meta = get_model_metadata()
    return render_template(
        "student_dashboard.html",
        project=PROJECT_INFO,
        user=user,
        model_meta=meta,
        performance_options=PERFORMANCE_CATEGORIES_INPUT,
        bounds=VALIDATION_BOUNDS,
    )


@student_bp.route("/api/student/profile", methods=["GET"])
@login_required()
def api_student_profile():
    """Fetch a student's stored academic profile, latest prediction, and history."""
    user = session["user"]
    requested_id = request.args.get("student_id") or user.get("linked_student_id") or "PG23CSB01"
    summary = get_student_summary(requested_id)
    meta = get_model_metadata()
    return jsonify(
        {
            "student_id": requested_id.upper(),
            "summary": summary,
            "model_metadata": meta,
        }
    )


@student_bp.route("/api/student/predict", methods=["POST"])
@login_required()
def api_student_predict():
    """Validate inputs, save record to SQLite, run ML prediction, gaps, and recommendations."""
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

    try:
        prediction = predict_student_outcome(feature_inputs)
        gaps = analyze_learning_gaps(feature_inputs)
        recommendations = generate_recommendations(
            feature_inputs, baseline_cgpa=prediction["predicted_cgpa"]
        )
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 503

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
    prediction_id = create_prediction(
        student_id=cleaned["student_id"],
        record_id=record_id,
        predicted_cgpa=prediction["predicted_cgpa"],
        performance_category=prediction["performance_category"],
        model_used=prediction["model_used"],
        is_synthetic_model=prediction["is_synthetic"],
        learning_gaps=gaps,
        recommendations=recommendations,
    )

    summary = get_student_summary(cleaned["student_id"])

    return jsonify(
        {
            "success": True,
            "prediction_id": prediction_id,
            "student": summary["student"],
            "inputs": feature_inputs,
            "prediction": prediction,
            "learning_gaps": gaps,
            "recommendations": recommendations,
            "prediction_history": summary["prediction_history"],
        }
    )


@student_bp.route("/api/student/simulate", methods=["POST"])
@login_required()
def api_student_simulate():
    """Run What-If Academic Performance Simulation using the trained ML model."""
    payload = request.get_json(silent=True) or {}
    orig_payload = payload.get("original") or payload
    sim_payload = payload.get("simulated") or {}

    orig_cleaned, orig_errors = validate_student_inputs(orig_payload, require_identity=False)
    if orig_errors:
        return jsonify({"error": "Baseline inputs invalid: " + " ".join(orig_errors)}), 400

    sim_combined = dict(orig_cleaned)
    for field in ("attendance_percentage", "internal_marks", "study_hours"):
        if field in sim_payload:
            sim_combined[field] = sim_payload[field]

    sim_cleaned, sim_errors = validate_student_inputs(sim_combined, require_identity=False)
    if sim_errors:
        return jsonify({"error": "Simulated inputs invalid: " + " ".join(sim_errors)}), 400

    try:
        result = run_what_if_simulation(
            original_inputs=orig_cleaned,
            simulated_attendance=sim_cleaned["attendance_percentage"],
            simulated_internal_marks=sim_cleaned["internal_marks"],
            simulated_study_hours=sim_cleaned["study_hours"],
        )
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 503

    student_id = str(payload.get("student_id", "")).strip().upper()
    if student_id:
        summary = get_student_summary(student_id)
        if summary:
            create_simulation(
                student_id=student_id,
                original_cgpa=result["original_cgpa"],
                simulated_cgpa=result["simulated_cgpa"],
                delta_cgpa=result["delta_cgpa"],
                original_inputs=result["original_inputs"],
                simulated_inputs=result["simulated_inputs"],
            )

    return jsonify({"success": True, "simulation": result})
