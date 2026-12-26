"""Database initialization and demonstration seed script for EDUPREDICT."""

from datetime import datetime, timezone
from werkzeug.security import generate_password_hash

from config import DB_PATH
from database.db import (
    create_academic_record,
    create_prediction,
    get_connection,
    init_schema,
    upsert_student,
)


DEFAULT_USERS = [
    ("student", "student123", "student", "Aarav Menon (Student)", "PG23CSB01"),
    ("teacher", "teacher123", "teacher", "Dr. Kavitha Nair (Faculty)", None),
]

DEMO_STUDENTS = [
    ("PG23CSB01", "Aarav Menon", "CSE", "S7", 7.85, 84.0, 76.0, 3.5, "Good"),
    ("PG23CSB02", "Diya Krishnan", "CSE", "S7", 9.10, 95.0, 91.0, 5.5, "Excellent"),
    ("PG23CSB03", "Rohan Varma", "CSE", "S7", 5.40, 62.0, 48.0, 1.5, "Below Average"),
    ("PG23CSB04", "Sneha Mathew", "CSE", "S7", 8.30, 89.0, 82.0, 4.2, "Good"),
    ("PG23CSB05", "Arjun Das", "CSE", "S7", 6.20, 71.0, 58.0, 2.2, "Average"),
    ("PG23CSB06", "Meera Nair", "CSE", "S7", 8.75, 92.0, 87.0, 4.8, "Excellent"),
    ("PG23CSB07", "Karthik Raj", "CSE", "S7", 4.95, 58.0, 43.0, 1.2, "Poor"),
    ("PG23CSB08", "Ananya Pillai", "CSE", "S7", 7.10, 79.0, 69.0, 3.0, "Average"),
]


def seed_default_users(db_path: str = DB_PATH) -> None:
    """Create default student and teacher login credentials if not present."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with get_connection(db_path) as conn:
        for username, raw_pw, role, full_name, linked_sid in DEFAULT_USERS:
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,)
            ).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO users (username, password_hash, role, full_name, linked_student_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        username,
                        generate_password_hash(raw_pw),
                        role,
                        full_name,
                        linked_sid,
                        now,
                    ),
                )


def seed_demo_students_if_empty(db_path: str = DB_PATH) -> int:
    """Seed demonstration students using the trained ML model if students table is empty."""
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if count > 0:
            return 0

    from ml.predictor import is_model_available, predict_student_outcome
    from ml.learning_gap import analyze_learning_gaps
    from ml.recommender import generate_recommendations

    if not is_model_available():
        return 0

    inserted = 0
    for sid, name, dept, sem, prev_cgpa, att, internal, study, prev_perf in DEMO_STUDENTS:
        upsert_student(sid, name, dept, sem, db_path=db_path)
        inputs = {
            "previous_cgpa": prev_cgpa,
            "attendance_percentage": att,
            "internal_marks": internal,
            "study_hours": study,
            "previous_performance": prev_perf,
        }
        rec_id = create_academic_record(
            sid,
            prev_cgpa,
            att,
            internal,
            study,
            prev_perf,
            db_path=db_path,
        )
        pred = predict_student_outcome(inputs)
        gaps = analyze_learning_gaps(inputs)
        recs = generate_recommendations(inputs, baseline_cgpa=pred["predicted_cgpa"])
        create_prediction(
            student_id=sid,
            record_id=rec_id,
            predicted_cgpa=pred["predicted_cgpa"],
            performance_category=pred["performance_category"],
            model_used=pred["model_used"],
            is_synthetic_model=pred["is_synthetic"],
            learning_gaps=gaps,
            recommendations=recs,
            db_path=db_path,
        )
        inserted += 1
    return inserted


def initialize_database(db_path: str = DB_PATH) -> None:
    """Initialize database schema, default users, and demo records."""
    init_schema(db_path)
    seed_default_users(db_path)
    seed_demo_students_if_empty(db_path)


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized successfully at: {DB_PATH}")
