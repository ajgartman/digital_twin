"""Train and evaluate sensor-specific pump fault classifiers.

This prototype loads already-extracted features from the SQLAlchemy ORM models.
It first averages windows within each experimental run and sensor channel, then
evaluates one sample per run with leave-one-run-out cross-validation. Run and
condition metadata are used only for grouping and labels, never as model features.

Examples:
    python train_fault_classifier_old.py --output-dir models
    python train_fault_classifier_old.py --sensor electric
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

SENSORS = ("electric", "vibration")
FEATURES = ("mean", "rms", "std", "peak")
MODEL_VERSION = "0.1.0-prototype"


class DatasetError(ValueError):
    """Raised when supplied data cannot be used safely for training."""


def load_run_features(
    sensor: str,
    speed_sp: int | None = None,
    process_rows: list[Any] | None = None,
    measurement_rows: list[Any] | None = None,
) -> tuple[pd.DataFrame, pd.Series, pd.Series, dict[str, Any]]:
    """Return one feature row per run from ORM objects, with channel aggregation.

    Supplying row lists is useful for callers that already manage their own
    database session. When omitted, the function expects the application to
    expose ``app.database.SessionLocal`` and its models in ``app.models``.
    """
    if sensor not in SENSORS:
        raise DatasetError(f"Unsupported sensor {sensor!r}; choose {', '.join(SENSORS)}")
    if process_rows is None or measurement_rows is None:
        try:
            from app.database.connection import SessionLocal
            from app.models.database.orm_models import (
                ElectricMeasurement,
                ProcessMeasurement,
                VibrationMeasurement,
            )
        except ImportError as exc:
            raise DatasetError(
                "Could not import SessionLocal and measurement models from the backend. "
                "Wire these imports to your backend package, or pass ORM rows to "
                "load_run_features()."
            ) from exc

        measurement_model = {
            "electric": ElectricMeasurement,
            "vibration": VibrationMeasurement,
        }[sensor]
        with SessionLocal() as session:
            process_rows = session.query(ProcessMeasurement).all()
            measurement_rows = session.query(measurement_model).all()

    process_rows = list(process_rows)
    measurement_rows = list(measurement_rows)
    process = pd.DataFrame(
        [
            {
                "id": row.id,
                "run_id": row.run_id,
                "condition_desc": row.condition_desc,
                "speed_sp": row.speed_sp,
            }
            for row in process_rows
        ],
        columns=["id", "run_id", "condition_desc", "speed_sp"],
    )
    measurements = pd.DataFrame(
        [
            {
                "process_measurement_id": row.process_measurement_id,
                "channel": row.channel,
                **{feature: getattr(row, feature) for feature in FEATURES},
            }
            for row in measurement_rows
        ],
        columns=["process_measurement_id", "channel", *FEATURES],
    )
    if process["id"].duplicated().any() or process["run_id"].duplicated().any():
        raise DatasetError("Process IDs and run IDs must be unique")
    if speed_sp is not None:
        process = process.loc[process["speed_sp"] == speed_sp].copy()
        selected_process_ids = set(process["id"])
        measurements = measurements.loc[
            measurements["process_measurement_id"].isin(selected_process_ids)
        ].copy()
        if process.empty:
            raise DatasetError(f"No process runs found for speed_sp={speed_sp}")
    if measurements[list(FEATURES)].isna().any().any():
        raise DatasetError(f"{sensor} features contain missing values")

    metadata = process[["id", "run_id", "condition_desc"]].copy()
    orphan_ids = set(measurements["process_measurement_id"]) - set(metadata["id"])
    if orphan_ids:
        raise DatasetError(f"{sensor} rows reference unknown process IDs: {sorted(orphan_ids)}")

    # Each run/channel contributes exactly one vector, regardless of window count.
    means = measurements.groupby(["process_measurement_id", "channel"], sort=True)[
        list(FEATURES)
    ].mean()
    wide = means.unstack("channel")
    wide.columns = [f"{feature}_channel_{channel}" for feature, channel in wide.columns]
    wide.index.name = "id"
    joined = metadata.set_index("id").join(wide, how="inner")
    feature_columns = list(wide.columns)
    if joined[feature_columns].isna().any().any():
        raise DatasetError("Aggregated feature table contains missing values")
    if joined["run_id"].duplicated().any():
        raise DatasetError("Expected one aggregated sample per experimental run")

    labels = joined["condition_desc"].replace(
        {"Healthy 1": "Healthy", "Healthy 2": "Healthy", "Healthy 3": "Healthy"}
    )
    X = joined[feature_columns].astype(float)
    groups = joined["run_id"].astype(str)
    summary = {
        "sensor": sensor,
        "speed_sp": speed_sp,
        "source": "database",
        "source_measurement_rows": int(len(measurements)),
        "aggregated_run_samples": int(len(joined)),
        "feature_count": int(len(feature_columns)),
        "feature_columns": feature_columns,
        "class_run_counts": labels.value_counts().sort_index().to_dict(),
        "missing_sensor_runs": sorted(set(metadata["run_id"]) - set(groups)),
        "aggregation": "mean per process measurement and sensor channel",
    }
    return X, labels.reset_index(drop=True), groups.reset_index(drop=True), summary


def candidate_models() -> dict[str, Any]:
    """Small, interpretable model set; scaling is confined to linear regression."""
    return {
        "decision_tree": DecisionTreeClassifier(
            class_weight="balanced", min_samples_leaf=2, random_state=42
        ),
        "logistic_regression": make_pipeline(
            StandardScaler(),
            LogisticRegression(
                class_weight="balanced", max_iter=3000, random_state=42
            ),
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=150,
            class_weight="balanced",
            min_samples_leaf=2,
            random_state=42,
            # The datasets are small; serial trees avoid worker startup overhead
            # repeated across the leave-one-run-out folds.
            n_jobs=1,
        ),
    }


def evaluate_model(model: Any, X: pd.DataFrame, y: pd.Series, groups: pd.Series) -> dict[str, Any]:
    """Generate one out-of-fold prediction for each run, holding each run out."""
    splitter = LeaveOneGroupOut()
    predictions = cross_val_predict(
        clone(model), X, y, groups=groups, cv=splitter, method="predict", n_jobs=1
    )
    class_names = sorted(y.unique())
    report = classification_report(
        y,
        predictions,
        labels=class_names,
        output_dict=True,
        zero_division=0,
    )
    return {
        "macro_f1": float(f1_score(y, predictions, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y, predictions, average="weighted", zero_division=0)),
        "class_labels": class_names,
        "confusion_matrix": confusion_matrix(y, predictions, labels=class_names).tolist(),
        "classification_report": report,
        "predictions": predictions,
    }


def train_sensor(sensor: str, speed_sp: int, output_dir: Path | None) -> dict[str, Any]:
    X, y, groups, data_summary = load_run_features(sensor, speed_sp=speed_sp)
    if y.nunique() < 2:
        raise DatasetError(f"{sensor} at speed_sp={speed_sp} has fewer than two classes")
    if y.groupby(groups).nunique().gt(1).any():
        raise DatasetError("A run contains inconsistent target labels")

    evaluations = {
        name: evaluate_model(model, X, y, groups)
        for name, model in candidate_models().items()
    }
    # Select by run-held-out macro-F1, then fit once on the complete training data.
    selected_name = max(evaluations, key=lambda name: evaluations[name]["macro_f1"])
    selected_model = clone(candidate_models()[selected_name]).fit(X, y)
    result: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "data": data_summary,
        "validation": "LeaveOneGroupOut by run_id; one out-of-fold prediction per run",
        "selection_metric": "macro_f1",
        "selected_model": selected_name,
        "evaluations": {},
    }
    for name, evaluation in evaluations.items():
        result["evaluations"][name] = {
            key: value for key, value in evaluation.items() if key != "predictions"
        }
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        model_path = output_dir / f"{sensor}_speed_{speed_sp}_fault_classifier.joblib"
        joblib.dump(
            {
                "pipeline": selected_model,
                "feature_columns": list(X.columns),
                "classes": list(selected_model.classes_),
                "model_version": MODEL_VERSION,
                "sensor": sensor,
                "speed_sp": speed_sp,
                "target": "condition_desc with healthy variants combined",
                "group_column": "run_id",
            },
            model_path,
        )
        result["model_path"] = str(model_path)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("models"))
    parser.add_argument("--sensor", choices=[*SENSORS, "both"], default="both")
    args = parser.parse_args()
    sensors = list(SENSORS) if args.sensor == "both" else [args.sensor]
    # Read process metadata once to discover the setpoints represented in the DB.
    try:
        from app.database.connection import SessionLocal
        from app.models.database.orm_models import ProcessMeasurement
    except ImportError as exc:
        raise DatasetError(
            "Could not import SessionLocal and ProcessMeasurement from the backend."
        ) from exc
    with SessionLocal() as session:
        speed_setpoints = sorted(
            {row[0] for row in session.query(ProcessMeasurement.speed_sp).distinct().all()}
        )
    if len(speed_setpoints) != 3:
        raise DatasetError(
            f"Expected 3 distinct speed setpoints, found {len(speed_setpoints)}: {speed_setpoints}"
        )
    outputs = {}
    for speed_sp in speed_setpoints:
        outputs[str(speed_sp)] = {
            sensor: train_sensor(sensor, speed_sp, args.output_dir)
            for sensor in sensors
        }
    report_path = args.output_dir / "evaluation_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(outputs, indent=2), encoding="utf-8")
    print(json.dumps(outputs, indent=2))
    print(f"\nSaved evaluation report: {report_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except DatasetError as exc:
        raise SystemExit(f"Dataset error: {exc}") from exc
