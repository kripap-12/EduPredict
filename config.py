"""Application configuration and domain constants for EDUPREDICT."""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(BASE_DIR, "models")
UPLOADS_DIR = os.path.join(DATA_DIR, "uploads")

DB_PATH = os.path.join(DATA_DIR, "edupredict.db")
SYNTHETIC_DATASET_PATH = os.path.join(DATA_DIR, "synthetic_student_performance_demo.csv")
MODEL_PATH = os.path.join(MODELS_DIR, "best_model.joblib")
METADATA_PATH = os.path.join(MODELS_DIR, "model_metadata.json")

SECRET_KEY = os.environ.get("EDUPREDICT_SECRET_KEY", "edupredict-pg23csb09-lbscek-2026")

PROJECT_INFO = {
    "app_name": "EDUPREDICT",
    "project_title": "Student Academic Performance Prediction Using Machine Learning",
    "project_group": "PG23CSB09",
    "institution": "LBS College of Engineering, Kasaragod",
}

NUMERIC_FEATURES = [
    "previous_cgpa",
    "attendance_percentage",
    "internal_marks",
    "study_hours",
]

CATEGORICAL_FEATURES = ["previous_performance"]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

PERFORMANCE_CATEGORIES_INPUT = [
    "Excellent",
    "Good",
    "Average",
    "Below Average",
    "Poor",
]

VALIDATION_BOUNDS = {
    "previous_cgpa": (0.0, 10.0),
    "attendance_percentage": (0.0, 100.0),
    "internal_marks": (0.0, 100.0),
    "study_hours": (0.0, 16.0),
}


def classify_cgpa(cgpa: float) -> str:
    """Map predicted CGPA (0-10 scale) to an academic performance category."""
    if cgpa >= 8.5:
        return "Excellent"
    if cgpa >= 7.0:
        return "Good"
    if cgpa >= 5.5:
        return "Average"
    return "At Risk"
