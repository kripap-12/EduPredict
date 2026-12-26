"""Learning Gap Identification module for EDUPREDICT (Module 3)."""

from typing import Any, Dict, List

from ml.predictor import load_model_and_metadata

FACTOR_META = {
    "attendance_percentage": {
        "label": "Attendance Percentage",
        "unit": "%",
    },
    "internal_marks": {
        "label": "Internal Assessment Marks",
        "unit": "/ 100",
    },
    "study_hours": {
        "label": "Daily Study Hours",
        "unit": "hrs/day",
    },
}


def analyze_learning_gaps(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Compare student values against high-performing student benchmarks from training data.

    Uses model feature importance to prioritize ranked improvement areas.
    """
    _, meta = load_model_and_metadata()
    benchmarks = meta["benchmarks"]
    importances = meta["feature_importance"]

    gap_items: List[Dict[str, Any]] = []
    for key, info in FACTOR_META.items():
        current = round(float(inputs[key]), 2)
        benchmark = round(float(benchmarks[key]), 2)
        raw_gap = round(benchmark - current, 2)
        abs_gap = round(max(0.0, raw_gap), 2)
        rel_gap_pct = round((abs_gap / benchmark) * 100.0, 1) if benchmark > 0 and abs_gap > 0 else 0.0
        importance = round(float(importances.get(key, 0.0)), 4)

        # Priority combines relative shortfall with model feature importance
        priority_score = round(rel_gap_pct * (0.4 + importance), 2) if abs_gap > 0 else 0.0
        status = "Gap Identified" if abs_gap > 0 else "Meets Benchmark"

        gap_items.append(
            {
                "feature": key,
                "label": info["label"],
                "unit": info["unit"],
                "current_value": current,
                "benchmark_value": benchmark,
                "absolute_gap": abs_gap,
                "relative_gap_pct": rel_gap_pct,
                "feature_importance": importance,
                "priority_score": priority_score,
                "status": status,
            }
        )

    ranked_all = sorted(gap_items, key=lambda x: x["priority_score"], reverse=True)
    for idx, item in enumerate(ranked_all, start=1):
        item["rank"] = idx

    identified = [item for item in ranked_all if item["absolute_gap"] > 0]

    return {
        "identified_count": len(identified),
        "ranked_gaps": ranked_all,
        "benchmark_source": (
            f"Median values from {benchmarks.get('high_performer_count', 'top')} "
            f"high-performing students (CGPA >= {benchmarks.get('cgpa_cutoff', 8.0)}) "
            f"in the training split."
        ),
        "scope_note": (
            "Learning gaps are evaluated across attendance, internal assessment marks, "
            "and daily study hours. Subject-level gaps are not identified because the "
            "current input features do not include subject-wise scores."
        ),
    }
