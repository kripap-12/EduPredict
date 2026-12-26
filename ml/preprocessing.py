"""Dataset preprocessing, validation, and column mapping for EDUPREDICT."""

from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from config import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    PERFORMANCE_CATEGORIES_INPUT,
    VALIDATION_BOUNDS,
)

DISALLOWED_CGPA_TARGET_NAMES = {
    "final_marks",
    "final_score",
    "total_marks",
    "marks",
    "exam_score",
    "percentage",
}


def inspect_csv(file_path: str) -> Dict[str, Any]:
    """Read a CSV file and return column names, row count, and preview rows."""
    df = pd.read_csv(file_path)
    columns = list(df.columns)
    lower_map = {c.lower().strip(): c for c in columns}

    suggested = {}
    aliases = {
        "previous_cgpa": ["previous_cgpa", "prev_cgpa", "previous_semester_cgpa", "cgpa_prev"],
        "attendance_percentage": ["attendance_percentage", "attendance", "attendance_pct"],
        "internal_marks": ["internal_marks", "internal_assessment_marks", "internals", "internal"],
        "study_hours": ["study_hours", "daily_study_hours", "study_hrs", "hours_studied"],
        "previous_performance": ["previous_performance", "prev_performance", "past_performance"],
        "target_cgpa": ["future_cgpa", "target_cgpa", "next_cgpa", "cgpa", "semester_cgpa"],
    }
    for canonical, candidates in aliases.items():
        for cand in candidates:
            if cand in lower_map:
                suggested[canonical] = lower_map[cand]
                break

    preview = df.head(5).fillna("").to_dict(orient="records")
    return {
        "columns": columns,
        "row_count": int(len(df)),
        "preview": preview,
        "suggested_mapping": suggested,
    }


def validate_and_prepare_dataset(
    df: pd.DataFrame,
    column_mapping: Optional[Dict[str, str]] = None,
    target_column: str = "future_cgpa",
) -> Tuple[pd.DataFrame, pd.Series]:
    """Validate mapped columns, enforce CGPA target restrictions, and clean data.

    Rejects mapping Final_Marks or >10-scale marks columns as CGPA.
    """
    if df.empty:
        raise ValueError("The uploaded dataset is empty.")

    target_col_clean = target_column.strip()
    if target_col_clean not in df.columns:
        raise ValueError(f"Target column '{target_col_clean}' was not found in the dataset.")

    if target_col_clean.lower() in DISALLOWED_CGPA_TARGET_NAMES:
        raise ValueError(
            f"Column '{target_col_clean}' represents marks/scores rather than CGPA. "
            "Do not treat Final_Marks as CGPA. Please select a valid 0–10 CGPA target column."
        )

    mapping = column_mapping or {col: col for col in ALL_FEATURES}
    missing_mappings = [feat for feat in ALL_FEATURES if feat not in mapping or not mapping[feat]]
    if missing_mappings:
        raise ValueError(
            f"Missing column mappings for required features: {', '.join(missing_mappings)}"
        )

    for feat, src_col in mapping.items():
        if src_col not in df.columns:
            raise ValueError(f"Mapped column '{src_col}' for '{feat}' does not exist in CSV.")

    if len(set(list(mapping.values()) + [target_col_clean])) < len(ALL_FEATURES) + 1:
        raise ValueError("Each feature and the target column must map to a distinct CSV column.")

    prepared = pd.DataFrame()
    for feat in ALL_FEATURES:
        prepared[feat] = df[mapping[feat]]

    y_raw = pd.to_numeric(df[target_col_clean], errors="coerce")

    valid_target_mask = y_raw.notna()
    prepared = prepared.loc[valid_target_mask].copy()
    y = y_raw.loc[valid_target_mask].astype(float)

    if len(y) < 30:
        raise ValueError(
            f"Dataset must contain at least 30 valid target rows after removing missing targets (found {len(y)})."
        )

    if float(y.max()) > 10.0 or float(y.min()) < 0.0:
        raise ValueError(
            f"Target column '{target_col_clean}' has values outside 0.0–10.0 "
            f"(min={y.min():.2f}, max={y.max():.2f}). "
            "Ensure you selected a CGPA column on a 0–10 scale and not Final_Marks."
        )

    for col in NUMERIC_FEATURES:
        prepared[col] = pd.to_numeric(prepared[col], errors="coerce")

    for col in CATEGORICAL_FEATURES:
        prepared[col] = prepared[col].where(prepared[col].notna(), None)
        prepared[col] = prepared[col].apply(
            lambda v: str(v).strip() if v is not None and str(v).strip() != "" else None
        )

    return prepared, y


def build_preprocessor() -> ColumnTransformer:
    """Create a scikit-learn ColumnTransformer for imputation and categorical encoding."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def validate_student_inputs(payload: Dict[str, Any], require_identity: bool = True) -> Tuple[Dict[str, Any], List[str]]:
    """Validate Student Portal or Simulator inputs and return cleaned values or error list."""
    errors: List[str] = []
    cleaned: Dict[str, Any] = {}

    if require_identity:
        sid = str(payload.get("student_id", "")).strip()
        sname = str(payload.get("student_name", "")).strip()
        if not sid:
            errors.append("Student ID is required.")
        elif len(sid) > 30:
            errors.append("Student ID must be 30 characters or fewer.")
        if not sname:
            errors.append("Student Name is required.")
        elif len(sname) > 80:
            errors.append("Student Name must be 80 characters or fewer.")
        cleaned["student_id"] = sid.upper()
        cleaned["student_name"] = sname
        cleaned["department"] = str(payload.get("department", "CSE")).strip() or "CSE"
        cleaned["semester"] = str(payload.get("semester", "S7")).strip() or "S7"

    labels = {
        "previous_cgpa": "Previous Semester CGPA",
        "attendance_percentage": "Attendance Percentage",
        "internal_marks": "Internal Assessment Marks",
        "study_hours": "Daily Study Hours",
    }

    for field, (low, high) in VALIDATION_BOUNDS.items():
        raw_val = payload.get(field)
        if raw_val is None or str(raw_val).strip() == "":
            errors.append(f"{labels[field]} is required.")
            continue
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            errors.append(f"{labels[field]} must be a valid number.")
            continue
        if val < low or val > high:
            errors.append(f"{labels[field]} must be between {low} and {high}.")
        else:
            cleaned[field] = round(val, 2)

    prev_perf = str(payload.get("previous_performance", "")).strip()
    if not prev_perf:
        errors.append("Previous Academic Performance category is required.")
    elif prev_perf not in PERFORMANCE_CATEGORIES_INPUT:
        errors.append(
            f"Previous Academic Performance must be one of: {', '.join(PERFORMANCE_CATEGORIES_INPUT)}."
        )
    else:
        cleaned["previous_performance"] = prev_perf

    return cleaned, errors
