"""Model training, evaluation, comparison, and persistence for EDUPREDICT."""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

from config import (
    ALL_FEATURES,
    METADATA_PATH,
    MODEL_PATH,
    MODELS_DIR,
    SYNTHETIC_DATASET_PATH,
)
from database.db import init_schema, save_model_run
from ml.dataset_generator import generate_synthetic_dataset
from ml.preprocessing import build_preprocessor, validate_and_prepare_dataset


def _compute_metrics(y_true: pd.Series, y_pred: np.ndarray) -> Dict[str, float]:
    """Calculate MAE, RMSE, and R2 evaluation metrics."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
    }


def _compute_feature_importance(
    pipeline: Pipeline, X_test: pd.DataFrame, y_test: pd.Series
) -> Dict[str, float]:
    """Compute normalized permutation importance across the 5 original input features."""
    perm = permutation_importance(
        pipeline,
        X_test,
        y_test,
        n_repeats=10,
        random_state=42,
        scoring="neg_root_mean_squared_error",
    )
    raw = {
        feat: max(0.0, float(imp))
        for feat, imp in zip(X_test.columns, perm.importances_mean)
    }
    total = sum(raw.values())
    if total > 0:
        return {k: round(v / total, 4) for k, v in raw.items()}

    # Fallback if all permutation importances are zero
    equal = round(1.0 / len(ALL_FEATURES), 4)
    return {feat: equal for feat in ALL_FEATURES}


def _compute_high_performer_benchmarks(X_train: pd.DataFrame, y_train: pd.Series) -> Dict[str, float]:
    """Calculate mean attendance, internal marks, and study hours of high-performing students."""
    high_mask = y_train >= 8.0
    if int(high_mask.sum()) < 15:
        threshold = float(y_train.quantile(0.75))
        high_mask = y_train >= threshold

    high_df = X_train.loc[high_mask]
    return {
        "attendance_percentage": round(float(high_df["attendance_percentage"].median()), 1),
        "internal_marks": round(float(high_df["internal_marks"].median()), 1),
        "study_hours": round(float(high_df["study_hours"].median()), 1),
        "high_performer_count": int(len(high_df)),
        "cgpa_cutoff": round(float(y_train.loc[high_mask].min()), 2),
    }


def train_and_evaluate(
    dataset_path: str = SYNTHETIC_DATASET_PATH,
    column_mapping: Optional[Dict[str, str]] = None,
    target_column: str = "future_cgpa",
    is_synthetic: bool = True,
    dataset_label: Optional[str] = None,
    save_to_db: bool = True,
) -> Dict[str, Any]:
    """Load dataset, train Random Forest and XGBoost on identical splits, select winner, and save."""
    if not os.path.exists(dataset_path):
        if dataset_path == SYNTHETIC_DATASET_PATH:
            generate_synthetic_dataset(dataset_path)
        else:
            raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

    raw_df = pd.read_csv(dataset_path)
    X, y = validate_and_prepare_dataset(
        raw_df,
        column_mapping=column_mapping,
        target_column=target_column,
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42
    )

    rf_pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            (
                "regressor",
                RandomForestRegressor(
                    n_estimators=200,
                    max_depth=12,
                    min_samples_split=4,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    xgb_pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            (
                "regressor",
                XGBRegressor(
                    n_estimators=200,
                    learning_rate=0.06,
                    max_depth=5,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    random_state=42,
                    objective="reg:squarederror",
                    n_jobs=-1,
                ),
            ),
        ]
    )

    rf_pipeline.fit(X_train, y_train)
    xgb_pipeline.fit(X_train, y_train)

    rf_preds = rf_pipeline.predict(X_test)
    xgb_preds = xgb_pipeline.predict(X_test)

    rf_metrics = _compute_metrics(y_test, rf_preds)
    xgb_metrics = _compute_metrics(y_test, xgb_preds)

    # Select best model primarily by lowest RMSE, tie-break by highest R2
    if (xgb_metrics["rmse"], -xgb_metrics["r2"]) <= (rf_metrics["rmse"], -rf_metrics["r2"]):
        selected_name = "XGBoost Regressor"
        selected_pipeline = xgb_pipeline
    else:
        selected_name = "Random Forest Regressor"
        selected_pipeline = rf_pipeline

    feature_importance = _compute_feature_importance(selected_pipeline, X_test, y_test)
    benchmarks = _compute_high_performer_benchmarks(X_train, y_train)

    os.makedirs(MODELS_DIR, exist_ok=True)
    joblib.dump(selected_pipeline, MODEL_PATH)

    ds_name = dataset_label or os.path.basename(dataset_path)
    metadata = {
        "dataset_name": ds_name,
        "is_synthetic": bool(is_synthetic),
        "row_count": int(len(X)),
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "selected_model": selected_name,
        "selection_criterion": "Lowest RMSE on 20% test split (tie-breaker: highest R²)",
        "models": {
            "Random Forest Regressor": rf_metrics,
            "XGBoost Regressor": xgb_metrics,
        },
        "feature_importance": feature_importance,
        "benchmarks": benchmarks,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    }

    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    if save_to_db:
        init_schema()
        save_model_run(
            dataset_name=ds_name,
            is_synthetic=is_synthetic,
            row_count=len(X),
            selected_model=selected_name,
            rf_metrics=rf_metrics,
            xgb_metrics=xgb_metrics,
            feature_importance=feature_importance,
            benchmarks=benchmarks,
        )

    return metadata


if __name__ == "__main__":
    result = train_and_evaluate()
    print(json.dumps(result, indent=2))
