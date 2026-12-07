from app.data.commmon.common import HEALTHY_RUNS_DICT
from app.processing.healthy_feature_pipeline import healthy_feature_pipeline


# Create healthy feature summaries for both sensor types at each speed.
for speed in HEALTHY_RUNS_DICT:
    print(f"Processing healthy runs at speed {speed}")
    healthy_feature_pipeline(HEALTHY_RUNS_DICT[speed])
