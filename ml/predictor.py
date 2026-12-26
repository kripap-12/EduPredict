"""Model loading and prediction interface for EDUPREDICT."""

import json
import os
from typing import Any, Dict, Optional, Tuple

import joblib
import pandas as pd

from config import ALL_FEATURES, METADATA_PATH, MODEL_PATH, classify_cgpa

_CACHED_MODEL = None
_CACHED_METADATA: Optional[Dict[str, Any]] = None
_CACHED_MTIME: Optional[float] = None


def is_model_available() -> bool:
    """Return True if a trained model and metadata exist on disk."""
    return os.path.exists(MODEL_PATH) and os.path.exists(METADATA_PATH)


def clear_model_cache() -> None:
    """Reset in-memory cached model so the next call reloads from disk."""
    global _CACHED_MODEL, _CACHED_METADATA, _CACHED_MTIME
    _CACHED_MODEL = None
    _CACHED_METADATA = None
    _CACHED_MTIME = None


def load_model_and_metadata() -> Tuple[Any, Dict[str, Any]]:
    """Load the saved sklearn/XGBoost Pipeline and its evaluation metadata."""
    global _CACHED_MODEL, _CACHED_METADATA, _CACHED_MTIME

    if not is_model_available():
        raise FileNotFoundError(
            "No trained ML model found. Run 'python -m ml.train_models' first."
        )

    mtime = os.path.getmtime(MODEL_PATH)
    if _CACHED_MODEL is None or _CACHED_METADATA is None or _CACHED_MTIME != mtime:
        _CACHED_MODEL = joblib.load(MODEL_PATH)
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            _CACHED_METADATA = json.load(f)
        _CACHED_MTIME = mtime

    return _CACHED_MODEL, _CACHED_METADATA


def get_model_metadata() -> Optional[Dict[str, Any]]:
    """Return current model metadata without failing if not yet trained."""
    if not is_model_available():
        return None
    _, meta = load_model_and_metadata()
    return meta


def predict_raw_cgpa(inputs: Dict[str, Any]) -> float:
    """Run the trained ML pipeline on a single feature dictionary and return bounded CGPA."""
    model, _ = load_model_and_metadata()
    row = {feat: inputs[feat] for feat in ALL_FEATURES}
    df = pd.DataFrame([row], columns=ALL_FEATURES)
    raw_pred = float(model.predict(df)[0])
    return round(max(0.0, min(10.0, raw_pred)), 2)


def predict_student_outcome(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Predict future CGPA, performance category, and attach active model metadata."""
    _, meta = load_model_and_metadata()
    predicted_cgpa = predict_raw_cgpa(inputs)
    category = classify_cgpa(predicted_cgpa)
    return {
        "predicted_cgpa": predicted_cgpa,
        "performance_category": category,
        "model_used": meta["selected_model"],
        "is_synthetic": bool(meta.get("is_synthetic", True)),
        "dataset_name": meta.get("dataset_name", "Unknown"),
    }
