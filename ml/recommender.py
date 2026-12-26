"""Personalized Recommendation System for EDUPREDICT (Module 4)."""

from typing import Any, Dict, List, Optional

from ml.predictor import load_model_and_metadata, predict_raw_cgpa

ACTION_DEFINITIONS = [
    {
        "feature": "attendance_percentage",
        "title": "Improve Class Attendance",
        "unit": "%",
        "step_delta": 10.0,
        "cap": 96.0,
        "advice_template": (
            "Increase attendance from {current}% to {target}% by maintaining "
            "consistent lecture attendance and minimizing avoidable absences."
        ),
    },
    {
        "feature": "internal_marks",
        "title": "Strengthen Internal Assessments",
        "unit": "/ 100",
        "step_delta": 12.0,
        "cap": 95.0,
        "advice_template": (
            "Raise internal assessment marks from {current} to {target} through "
            "timely assignment submissions, lab preparation, and series exam revision."
        ),
    },
    {
        "feature": "study_hours",
        "title": "Increase Focused Daily Study Hours",
        "unit": "hrs/day",
        "step_delta": 1.5,
        "cap": 7.5,
        "advice_template": (
            "Increase structured daily study time from {current} to {target} hrs/day "
            "using scheduled problem-solving and weekly concept reviews."
        ),
    },
]


def generate_recommendations(
    inputs: Dict[str, Any],
    baseline_cgpa: Optional[float] = None,
) -> Dict[str, Any]:
    """Perturb one modifiable factor at a time using the trained ML model and rank by delta CGPA."""
    _, meta = load_model_and_metadata()
    benchmarks = meta["benchmarks"]

    base_pred = baseline_cgpa if baseline_cgpa is not None else predict_raw_cgpa(inputs)

    recommendations: List[Dict[str, Any]] = []
    for action in ACTION_DEFINITIONS:
        feat = action["feature"]
        current_val = float(inputs[feat])
        benchmark_val = float(benchmarks.get(feat, current_val))

        # Target the higher of (current + step) or benchmark, capped at realistic upper bound
        candidate_target = max(current_val + action["step_delta"], benchmark_val)
        target_val = round(min(action["cap"], candidate_target), 1)

        if target_val <= current_val:
            recommendations.append(
                {
                    "feature": feat,
                    "title": action["title"],
                    "current_value": round(current_val, 1),
                    "target_value": round(current_val, 1),
                    "unit": action["unit"],
                    "estimated_new_cgpa": base_pred,
                    "estimated_delta_cgpa": 0.0,
                    "action_text": (
                        f"Maintain your strong {action['title'].lower()} "
                        f"(currently {round(current_val, 1)} {action['unit']})."
                    ),
                    "already_optimal": True,
                }
            )
            continue

        perturbed = dict(inputs)
        perturbed[feat] = target_val
        new_pred = predict_raw_cgpa(perturbed)
        delta = round(new_pred - base_pred, 2)

        recommendations.append(
            {
                "feature": feat,
                "title": action["title"],
                "current_value": round(current_val, 1),
                "target_value": target_val,
                "unit": action["unit"],
                "estimated_new_cgpa": new_pred,
                "estimated_delta_cgpa": delta,
                "action_text": action["advice_template"].format(
                    current=round(current_val, 1),
                    target=target_val,
                ),
                "already_optimal": False,
            }
        )

    # Sort descending by estimated CGPA gain, keeping non-optimal actionable items first
    recommendations.sort(
        key=lambda x: (not x["already_optimal"], x["estimated_delta_cgpa"]),
        reverse=True,
    )
    for idx, rec in enumerate(recommendations, start=1):
        rec["priority_rank"] = idx

    return {
        "baseline_cgpa": base_pred,
        "recommendations": recommendations,
        "disclaimer": (
            "Model-based estimates only: Projected CGPA changes are computed by evaluating "
            "single-feature adjustments through the trained ML model and are not guaranteed improvements."
        ),
    }
