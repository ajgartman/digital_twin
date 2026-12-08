"""Classify one database run using the models for its speed setpoint.

Example:
    python classify_run.py --run-id M2_75_loose_foot_motor_0 --speed-sp 75
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

import joblib
import pandas as pd
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models.database.orm_models import (
    ElectricMeasurement,
    ProcessMeasurement,
    VibrationMeasurement,
)

FEATURES = ("mean", "rms", "std", "peak")
SENSOR_MODELS = {
    "electric": ElectricMeasurement,
    "vibration": VibrationMeasurement,
}


class PredictionInputError(ValueError):
    """Raised when feature input does not match the trained model schema."""


def predict_fault(
    model_path: str | Path, measurements: Iterable[Mapping[str, Any]]
) -> dict[str, Any]:
    """Classify extracted sensor features using a speed-specific model."""
    artifact = joblib.load(model_path)
    if not isinstance(artifact, dict) or not {
        "pipeline", "feature_columns", "sensor"
    } <= set(artifact):
        raise PredictionInputError("Model artifact is missing required metadata")

    frame = pd.DataFrame(list(measurements))
    required = {"channel", *FEATURES}
    if frame.empty:
        raise PredictionInputError("At least one measurement row is required")
    if missing := required - set(frame.columns):
        raise PredictionInputError(f"Missing input fields: {sorted(missing)}")
    try:
        frame["channel"] = pd.to_numeric(frame["channel"], errors="raise")
        frame[list(FEATURES)] = frame[list(FEATURES)].apply(
            pd.to_numeric, errors="raise"
        )
    except (TypeError, ValueError) as exc:
        raise PredictionInputError("Channel and feature values must be numeric") from exc
    if frame[list(FEATURES)].isna().any().any():
        raise PredictionInputError("Feature values cannot be missing")

    per_channel = frame.groupby("channel", sort=True)[list(FEATURES)].mean()
    values: dict[str, float] = {}
    for channel, row in per_channel.iterrows():
        for feature in FEATURES:
            values[f"{feature}_channel_{channel:g}"] = float(row[feature])

    expected = list(artifact["feature_columns"])
    absent = [column for column in expected if column not in values]
    extra = [column for column in values if column not in expected]
    if absent or extra:
        raise PredictionInputError(
            f"Input channels do not match {artifact['sensor']} model; "
            f"missing features={absent}, unexpected features={extra}"
        )

    X = pd.DataFrame([[values[column] for column in expected]], columns=expected)
    model = artifact["pipeline"]
    predicted = str(model.predict(X)[0])
    probabilities = model.predict_proba(X)[0]
    probability_map = {
        str(label): float(probability)
        for label, probability in zip(model.classes_, probabilities)
    }
    return {
        "predicted_fault": predicted,
        "confidence": probability_map[predicted],
        "confidence_kind": "uncalibrated_model_probability",
        "probabilities": probability_map,
        "model_version": artifact.get("model_version", "unknown"),
        "sensor": artifact["sensor"],
    }


def orm_to_dict(record: Any) -> dict[str, Any]:
    """Convert an SQLAlchemy ORM object into a dictionary."""
    return {
        column.name: getattr(record, column.name)
        for column in record.__table__.columns
    }


def classify_run(run_id: str, speed_sp: int) -> dict[str, Any]:
    """Classify a run, requiring its speed setpoint to choose the right models."""
    with SessionLocal() as session:
        statement = select(ProcessMeasurement).where(
            ProcessMeasurement.run_id == run_id
        )
        process_row = session.scalar(statement)
        if process_row is None:
            raise ValueError(f"Run {run_id!r} not found.")
        if process_row.speed_sp != speed_sp:
            raise ValueError(
                f"Run {run_id!r} has speed_sp={process_row.speed_sp}, "
                f"not the supplied speed_sp={speed_sp}."
            )

        results: dict[str, Any] = {
            "run_id": run_id,
            "speed_sp": speed_sp,
            "known_condition_for_comparison_only": str(process_row.condition_desc),
            "sensor_results": {},
        }
        for sensor, model_class in SENSOR_MODELS.items():
            model_path = (
                Path(__file__).parent
                / "training_script"
                / "models"
                / f"{sensor}_speed_{speed_sp}_fault_classifier.joblib"
            )
            if not model_path.exists():
                results["sensor_results"][sensor] = {
                    "available": False,
                    "reason": f"Model not found: {model_path}",
                }
                continue

            statement = select(model_class).where(
                model_class.process_measurement_id == process_row.id
            )
            run_rows = session.scalars(statement).all()
            if not run_rows:
                results["sensor_results"][sensor] = {
                    "available": False,
                    "reason": "No measurements for this run.",
                }
                continue

            measurements = [orm_to_dict(row) for row in run_rows]
            try:
                prediction = predict_fault(model_path, measurements)
            except PredictionInputError as exc:
                results["sensor_results"][sensor] = {
                    "available": False,
                    "reason": str(exc),
                }
                continue

            results["sensor_results"][sensor] = {
                "available": True,
                "measurement_rows_used": len(run_rows),
                **prediction,
            }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--speed-sp", required=True, type=int)
    args = parser.parse_args()

    result = classify_run(args.run_id, args.speed_sp)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    trial_run = classify_run("M2_50_healthy_1_0",50)
    print(trial_run)
    raise SystemExit(main())
