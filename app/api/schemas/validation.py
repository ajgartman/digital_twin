from pydantic import BaseModel
from typing import Any


class ValidationSummary(BaseModel):
    feature_count: int
    evaluated_features: int
    check_failures: dict[str,int]
    check_unknowns: dict[str,int]
    features_with_any_violation: int
    features_with_any_violation_rate: float
    run_status:str
    max_envelope_ratio:float


class ValidationResponse(BaseModel):
    run_id: str
    electric_summary: ValidationSummary
    vibration_summary: ValidationSummary
    status: str


class ViolationData(BaseModel):
    electric_violations: int
    electric_violations_rate: float
    vibration_violations: int
    vibration_violations_rate: float


class ControllerResponse(BaseModel):
    run_id: str
    status: str
    electric_index: float
    vibration_index: float
    speed: float
    latest_results: Any
    process_data: Any
    violation_data: ViolationData
    healthy_process_baseline: Any
    fault_classification_data: Any