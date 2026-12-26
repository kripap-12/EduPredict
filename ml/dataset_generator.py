"""Synthetic demonstration dataset generator for EDUPREDICT.

NOTE: This module generates a clearly labelled SYNTHETIC dataset strictly for
demonstration and testing purposes when no verified real-world CGPA dataset is
provided. Results on synthetic data must never be presented as real student
outcomes or real-world model accuracy.
"""

import os
import numpy as np
import pandas as pd

from config import SYNTHETIC_DATASET_PATH


def generate_synthetic_dataset(
    output_path: str = SYNTHETIC_DATASET_PATH,
    num_samples: int = 600,
    seed: int = 42,
) -> pd.DataFrame:
    """Create a synthetic student academic performance dataset with realistic patterns."""
    rng = np.random.default_rng(seed)

    previous_cgpa = np.clip(rng.normal(loc=7.25, scale=1.15, size=num_samples), 4.0, 9.8)

    # Attendance correlates moderately with prior CGPA
    attendance_percentage = np.clip(
        52.0 + 4.3 * previous_cgpa + rng.normal(0.0, 8.5, size=num_samples),
        40.0,
        100.0,
    )

    # Internal marks correlate with prior CGPA and attendance
    internal_marks = np.clip(
        18.0
        + 5.2 * previous_cgpa
        + 0.22 * attendance_percentage
        + rng.normal(0.0, 7.0, size=num_samples),
        20.0,
        100.0,
    )

    # Daily study hours correlate with academic habits
    study_hours = np.clip(
        0.5 + 0.38 * previous_cgpa + rng.normal(0.0, 1.0, size=num_samples),
        0.5,
        9.0,
    )

    # Categorical previous academic performance derived from previous_cgpa with slight noise
    noisy_score = previous_cgpa + rng.normal(0.0, 0.35, size=num_samples)
    previous_performance = []
    for val in noisy_score:
        if val >= 8.5:
            previous_performance.append("Excellent")
        elif val >= 7.2:
            previous_performance.append("Good")
        elif val >= 6.0:
            previous_performance.append("Average")
        elif val >= 5.0:
            previous_performance.append("Below Average")
        else:
            previous_performance.append("Poor")

    perf_bonus_map = {
        "Excellent": 0.25,
        "Good": 0.12,
        "Average": 0.0,
        "Below Average": -0.15,
        "Poor": -0.30,
    }
    perf_bonus = np.array([perf_bonus_map[p] for p in previous_performance])

    # Non-linear synthetic relationship for future CGPA (so tree ensembles learn meaningful splits)
    att_effect = 0.022 * (attendance_percentage - 75.0) - 0.0003 * np.maximum(0.0, 75.0 - attendance_percentage) ** 2
    internal_effect = 0.028 * (internal_marks - 65.0)
    study_effect = 0.26 * np.log1p(study_hours) - 0.32
    future_cgpa = np.clip(
        0.58 * previous_cgpa
        + 2.85
        + att_effect
        + internal_effect
        + study_effect
        + perf_bonus
        + rng.normal(0.0, 0.24, size=num_samples),
        2.5,
        10.0,
    )

    df = pd.DataFrame(
        {
            "student_id": [f"SYN{1001 + i}" for i in range(num_samples)],
            "previous_cgpa": np.round(previous_cgpa, 2),
            "attendance_percentage": np.round(attendance_percentage, 1),
            "internal_marks": np.round(internal_marks, 1),
            "study_hours": np.round(study_hours, 1),
            "previous_performance": previous_performance,
            "future_cgpa": np.round(future_cgpa, 2),
        }
    )

    # Introduce ~2.5% missing values in selected feature columns so preprocessing handles real-world gaps
    for col in ["attendance_percentage", "internal_marks", "study_hours", "previous_performance"]:
        mask = rng.random(num_samples) < 0.025
        df.loc[mask, col] = np.nan

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    generated = generate_synthetic_dataset()
    print(f"Generated synthetic demonstration dataset: {SYNTHETIC_DATASET_PATH} ({len(generated)} rows)")
