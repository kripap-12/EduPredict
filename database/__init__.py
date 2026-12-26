"""Database package for EDUPREDICT."""

from database.db import (
    create_academic_record,
    create_prediction,
    create_simulation,
    delete_student,
    get_all_students_overview,
    get_connection,
    get_latest_model_run,
    get_student_summary,
    get_teacher_analytics,
    get_user_by_username,
    init_schema,
    save_model_run,
    update_student_record,
    upsert_student,
)

__all__ = [
    "get_connection",
    "init_schema",
    "get_user_by_username",
    "upsert_student",
    "create_academic_record",
    "create_prediction",
    "create_simulation",
    "get_student_summary",
    "get_all_students_overview",
    "get_teacher_analytics",
    "update_student_record",
    "delete_student",
    "save_model_run",
    "get_latest_model_run",
]
