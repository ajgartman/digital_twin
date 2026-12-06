import pytest

from app.models.database.orm_models import ProcessMeasurement


# Small, deliberate sample of known healthy runs at one setpoint. These run IDs
# are listed in app/data/commmon/common.py and should exist in the configured DB.
SAMPLE_RUN_IDS = [
    "M2_50_healthy_1_0",
    "M2_50_healthy_2_0",
    "M2_50_healthy_3_0",]


@pytest.mark.parametrize("run_id", SAMPLE_RUN_IDS)
def test_existing_run_preserves_measurement_relationships(readonly_db_session, run_id):
    run = readonly_db_session.query(ProcessMeasurement).filter_by(run_id=run_id).one_or_none()
    assert run is not None, f"No process measurement found for configured run {run_id!r}"
    assert run.run_id == run_id

    # A successful relationship check should not pass vacuously on empty lists.
    assert run.electric_measurements, f"No electric measurements stored for {run_id}"
    assert run.vibration_measurements, f"No vibration measurements stored for {run_id}"

    # Check child foreign-key and ORM relationship resolution to the selected parent.
    assert all(row.process_measurement_id == run.id for row in run.electric_measurements)
    assert all(row.process_measurement.run_id == run_id for row in run.electric_measurements)
    assert all(row.process_measurement_id == run.id for row in run.vibration_measurements)
    assert all(row.process_measurement.run_id == run_id for row in run.vibration_measurements)

    # Measurement identifiers and channels must be present in both sensor modalities.
    assert all(row.channel is not None and row.measurement_id is not None
               for row in [*run.electric_measurements, *run.vibration_measurements])
