from app.data.commmon.common import HEALTHY_RUNS_DICT
from app.processing.healthy_setpoint_pipeline import save_setpoint_baseline


# Create healthy baselines for both sensor types at each speed.
for speed in HEALTHY_RUNS_DICT:
    print(f"Creating healthy baseline for speed {speed}")
    save_setpoint_baseline(speed, HEALTHY_RUNS_DICT)
