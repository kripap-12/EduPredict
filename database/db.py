"""SQLite database operations and CRUD helpers for EDUPREDICT."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config import DB_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Return a SQLite connection with Row factory and foreign keys enabled."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(db_path: str = DB_PATH) -> None:
    """Create all database tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student', 'teacher')),
                full_name TEXT NOT NULL,
                linked_student_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                department TEXT DEFAULT 'Computer Science & Engineering',
                semester TEXT DEFAULT 'S7',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS academic_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                previous_cgpa REAL NOT NULL,
                attendance_percentage REAL NOT NULL,
                internal_marks REAL NOT NULL,
                study_hours REAL NOT NULL,
                previous_performance TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                record_id INTEGER NOT NULL,
                predicted_cgpa REAL NOT NULL,
                performance_category TEXT NOT NULL,
                model_used TEXT NOT NULL,
                is_synthetic_model INTEGER NOT NULL DEFAULT 1,
                learning_gaps_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
                FOREIGN KEY (record_id) REFERENCES academic_records(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS simulations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                original_cgpa REAL NOT NULL,
                simulated_cgpa REAL NOT NULL,
                delta_cgpa REAL NOT NULL,
                original_inputs_json TEXT NOT NULL,
                simulated_inputs_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS model_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_name TEXT NOT NULL,
                is_synthetic INTEGER NOT NULL DEFAULT 1,
                row_count INTEGER NOT NULL,
                selected_model TEXT NOT NULL,
                rf_metrics_json TEXT NOT NULL,
                xgb_metrics_json TEXT NOT NULL,
                feature_importance_json TEXT NOT NULL,
                benchmarks_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def get_user_by_username(username: str, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    """Fetch a user account by username."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username.strip(),)
        ).fetchone()
        return dict(row) if row else None


def upsert_student(
    student_id: str,
    student_name: str,
    department: str = "Computer Science & Engineering",
    semester: str = "S7",
    db_path: str = DB_PATH,
) -> None:
    """Create or update a student profile."""
    now = _utc_now()
    sid = student_id.strip().upper()
    name = student_name.strip()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT student_id FROM students WHERE student_id = ?", (sid,)
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE students
                SET student_name = ?, department = ?, semester = ?, updated_at = ?
                WHERE student_id = ?
                """,
                (name, department, semester, now, sid),
            )
        else:
            conn.execute(
                """
                INSERT INTO students (student_id, student_name, department, semester, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sid, name, department, semester, now, now),
            )


def create_academic_record(
    student_id: str,
    previous_cgpa: float,
    attendance_percentage: float,
    internal_marks: float,
    study_hours: float,
    previous_performance: str,
    db_path: str = DB_PATH,
) -> int:
    """Insert an academic record for a student and return its record ID."""
    now = _utc_now()
    sid = student_id.strip().upper()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO academic_records (
                student_id, previous_cgpa, attendance_percentage,
                internal_marks, study_hours, previous_performance, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                float(previous_cgpa),
                float(attendance_percentage),
                float(internal_marks),
                float(study_hours),
                previous_performance,
                now,
            ),
        )
        return int(cur.lastrowid)


def create_prediction(
    student_id: str,
    record_id: int,
    predicted_cgpa: float,
    performance_category: str,
    model_used: str,
    is_synthetic_model: bool,
    learning_gaps: Dict[str, Any],
    recommendations: Dict[str, Any],
    db_path: str = DB_PATH,
) -> int:
    """Store a prediction and its associated learning gaps and recommendations."""
    now = _utc_now()
    sid = student_id.strip().upper()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO predictions (
                student_id, record_id, predicted_cgpa, performance_category,
                model_used, is_synthetic_model, learning_gaps_json,
                recommendations_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                record_id,
                round(float(predicted_cgpa), 2),
                performance_category,
                model_used,
                1 if is_synthetic_model else 0,
                json.dumps(learning_gaps),
                json.dumps(recommendations),
                now,
            ),
        )
        return int(cur.lastrowid)


def create_simulation(
    student_id: str,
    original_cgpa: float,
    simulated_cgpa: float,
    delta_cgpa: float,
    original_inputs: Dict[str, Any],
    simulated_inputs: Dict[str, Any],
    db_path: str = DB_PATH,
) -> int:
    """Persist a What-If simulation run."""
    now = _utc_now()
    sid = student_id.strip().upper()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO simulations (
                student_id, original_cgpa, simulated_cgpa, delta_cgpa,
                original_inputs_json, simulated_inputs_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                round(float(original_cgpa), 2),
                round(float(simulated_cgpa), 2),
                round(float(delta_cgpa), 2),
                json.dumps(original_inputs),
                json.dumps(simulated_inputs),
                now,
            ),
        )
        return int(cur.lastrowid)


def get_student_summary(student_id: str, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    """Return student profile, latest record, latest prediction, and histories."""
    sid = student_id.strip().upper()
    with get_connection(db_path) as conn:
        student = conn.execute(
            "SELECT * FROM students WHERE student_id = ?", (sid,)
        ).fetchone()
        if not student:
            return None

        latest_record = conn.execute(
            """
            SELECT * FROM academic_records
            WHERE student_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (sid,),
        ).fetchone()

        pred_rows = conn.execute(
            """
            SELECT p.*, ar.previous_cgpa, ar.attendance_percentage,
                   ar.internal_marks, ar.study_hours, ar.previous_performance
            FROM predictions p
            JOIN academic_records ar ON p.record_id = ar.id
            WHERE p.student_id = ?
            ORDER BY p.id DESC
            """,
            (sid,),
        ).fetchall()

        predictions: List[Dict[str, Any]] = []
        for row in pred_rows:
            item = dict(row)
            item["learning_gaps"] = json.loads(item.pop("learning_gaps_json"))
            item["recommendations"] = json.loads(item.pop("recommendations_json"))
            item["is_synthetic_model"] = bool(item["is_synthetic_model"])
            predictions.append(item)

        sim_rows = conn.execute(
            """
            SELECT * FROM simulations
            WHERE student_id = ?
            ORDER BY id DESC LIMIT 10
            """,
            (sid,),
        ).fetchall()

        simulations: List[Dict[str, Any]] = []
        for row in sim_rows:
            item = dict(row)
            item["original_inputs"] = json.loads(item.pop("original_inputs_json"))
            item["simulated_inputs"] = json.loads(item.pop("simulated_inputs_json"))
            simulations.append(item)

        return {
            "student": dict(student),
            "latest_record": dict(latest_record) if latest_record else None,
            "latest_prediction": predictions[0] if predictions else None,
            "prediction_history": predictions,
            "simulation_history": simulations,
        }


def get_all_students_overview(db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    """Return every student with their latest academic record and prediction."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                s.student_id,
                s.student_name,
                s.department,
                s.semester,
                s.updated_at,
                ar.id AS record_id,
                ar.previous_cgpa,
                ar.attendance_percentage,
                ar.internal_marks,
                ar.study_hours,
                ar.previous_performance,
                p.id AS prediction_id,
                p.predicted_cgpa,
                p.performance_category,
                p.model_used,
                p.is_synthetic_model,
                p.created_at AS predicted_at
            FROM students s
            LEFT JOIN academic_records ar ON ar.id = (
                SELECT id FROM academic_records
                WHERE student_id = s.student_id
                ORDER BY id DESC LIMIT 1
            )
            LEFT JOIN predictions p ON p.id = (
                SELECT id FROM predictions
                WHERE student_id = s.student_id
                ORDER BY id DESC LIMIT 1
            )
            ORDER BY s.updated_at DESC, s.student_id ASC
            """
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            if item["is_synthetic_model"] is not None:
                item["is_synthetic_model"] = bool(item["is_synthetic_model"])
            result.append(item)
        return result


def get_teacher_analytics(db_path: str = DB_PATH) -> Dict[str, Any]:
    """Compute class-level summary metrics and chart datasets from SQLite."""
    students = get_all_students_overview(db_path)
    total_students = len(students)

    predicted = [s for s in students if s["predicted_cgpa"] is not None]
    at_risk = [s for s in predicted if s["performance_category"] == "At Risk"]

    categories = {"Excellent": 0, "Good": 0, "Average": 0, "At Risk": 0}
    for s in predicted:
        cat = s["performance_category"]
        if cat in categories:
            categories[cat] += 1

    avg_predicted_cgpa = (
        round(sum(s["predicted_cgpa"] for s in predicted) / len(predicted), 2)
        if predicted
        else 0.0
    )
    records = [s for s in students if s["attendance_percentage"] is not None]
    avg_attendance = (
        round(sum(s["attendance_percentage"] for s in records) / len(records), 1)
        if records
        else 0.0
    )
    avg_internal_marks = (
        round(sum(s["internal_marks"] for s in records) / len(records), 1)
        if records
        else 0.0
    )
    avg_study_hours = (
        round(sum(s["study_hours"] for s in records) / len(records), 1)
        if records
        else 0.0
    )

    return {
        "total_students": total_students,
        "predicted_count": len(predicted),
        "at_risk_count": len(at_risk),
        "avg_predicted_cgpa": avg_predicted_cgpa,
        "avg_attendance": avg_attendance,
        "avg_internal_marks": avg_internal_marks,
        "avg_study_hours": avg_study_hours,
        "category_distribution": categories,
        "at_risk_students": at_risk,
        "students": students,
    }


def update_student_record(
    student_id: str,
    student_name: str,
    department: str,
    semester: str,
    db_path: str = DB_PATH,
) -> bool:
    """Update student metadata (CRUD Update)."""
    sid = student_id.strip().upper()
    now = _utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE students
            SET student_name = ?, department = ?, semester = ?, updated_at = ?
            WHERE student_id = ?
            """,
            (student_name.strip(), department.strip(), semester.strip(), now, sid),
        )
        return cur.rowcount > 0


def delete_student(student_id: str, db_path: str = DB_PATH) -> bool:
    """Delete a student and cascade-remove records, predictions, and simulations (CRUD Delete)."""
    sid = student_id.strip().upper()
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM students WHERE student_id = ?", (sid,))
        return cur.rowcount > 0


def save_model_run(
    dataset_name: str,
    is_synthetic: bool,
    row_count: int,
    selected_model: str,
    rf_metrics: Dict[str, Any],
    xgb_metrics: Dict[str, Any],
    feature_importance: Dict[str, float],
    benchmarks: Dict[str, float],
    db_path: str = DB_PATH,
) -> int:
    """Log an ML training & evaluation run to SQLite."""
    now = _utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO model_runs (
                dataset_name, is_synthetic, row_count, selected_model,
                rf_metrics_json, xgb_metrics_json, feature_importance_json,
                benchmarks_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dataset_name,
                1 if is_synthetic else 0,
                int(row_count),
                selected_model,
                json.dumps(rf_metrics),
                json.dumps(xgb_metrics),
                json.dumps(feature_importance),
                json.dumps(benchmarks),
                now,
            ),
        )
        return int(cur.lastrowid)


def get_latest_model_run(db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    """Fetch the most recent model training run."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM model_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["is_synthetic"] = bool(item["is_synthetic"])
        item["rf_metrics"] = json.loads(item.pop("rf_metrics_json"))
        item["xgb_metrics"] = json.loads(item.pop("xgb_metrics_json"))
        item["feature_importance"] = json.loads(item.pop("feature_importance_json"))
        item["benchmarks"] = json.loads(item.pop("benchmarks_json"))
        return item
