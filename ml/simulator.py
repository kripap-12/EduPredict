"""What-If Academic Performance Simulator for EDUPREDICT (Module 5)."""

from typing import Any, Dict

from config import classify_cgpa
from ml.predictor import load_model_and_metadata, predict_raw_cgpa


def run_what_if_simulation(
    original_inputs: Dict[str, Any],
    simulated_attendance: float,
    simulated_internal_marks: float,
    simulated_study_hours: float,
) -> Dict[str, Any]:
    """Compare original vs simulated predictions using the exact same trained ML model."""
    _, meta = load_model_and_metadata()

    sim_inputs = dict(original_inputs)
    sim_inputs["attendance_percentage"] = round(float(simulated_attendance), 2)
    sim_inputs["internal_marks"] = round(float(simulated_internal_marks), 2)
    sim_inputs["study_hours"] = round(float(simulated_study_hours), 2)

    original_cgpa = predict_raw_cgpa(original_inputs)
    simulated_cgpa = predict_raw_cgpa(sim_inputs)
    delta_cgpa = round(simulated_cgpa - original_cgpa, 2)

    return {
        "original_cgpa": original_cgpa,
        "simulated_cgpa": simulated_cgpa,
        "delta_cgpa": delta_cgpa,
        "original_category": classify_cgpa(original_cgpa),
        "simulated_category": classify_cgpa(simulated_cgpa),
        "original_inputs": {
            "previous_cgpa": float(original_inputs["previous_cgpa"]),
            "attendance_percentage": float(original_inputs["attendance_percentage"]),
            "internal_marks": float(original_inputs["internal_marks"]),
            "study_hours": float(original_inputs["study_hours"]),
            "previous_performance": original_inputs["previous_performance"],
        },
        "simulated_inputs": {
            "previous_cgpa": float(sim_inputs["previous_cgpa"]),
            "attendance_percentage": sim_inputs["attendance_percentage"],
            "internal_marks": sim_inputs["internal_marks"],
            "study_hours": sim_inputs["study_hours"],
            "previous_performance": sim_inputs["previous_performance"],
        },
        "model_used": meta["selected_model"],
        "is_synthetic": bool(meta.get("is_synthetic", True)),
    }
