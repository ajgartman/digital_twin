import time

import pandas as pd
import pytest

from app.models.validation.validation_logic import compare_feature


def test_anomaly_scoring_latency_under_250ms(record_property):
    observed = pd.DataFrame([{"mean": 1.0, "std": 0.1}])
    baseline = pd.DataFrame([{"median": 1.0, "std_median": 0.1, "loo_mean_tolerance": 0.1,
                              "loo_std_tolerance": 0.1, "mad": 0.0,
                              "btw_run_std": 0.0, "btw_run_std_spread": 0.0}])
    started = time.perf_counter()
    for _ in range(1000):
        compare_feature(observed, baseline)
    elapsed_ms = (time.perf_counter() - started) * 1000
    record_property("scoring_1000_comparisons_ms", f"{elapsed_ms:.3f}")
    print(f"Anomaly scoring (1000 compare_feature calls): {elapsed_ms:.3f} ms")
    assert elapsed_ms < 250, f"anomaly scoring took {elapsed_ms:.3f} ms"
