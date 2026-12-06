import time

import numpy as np
import pandas as pd
import pytest

from app.processing.feature_extraction_pipeline import extract_features_series, extract_features_dataframe


@pytest.mark.parametrize("values", [[], [1, 2, 3], [0.0, -2.0, 2.0]])
def test_feature_extraction_invalid_or_expected(values):
    if not values:
        with pytest.raises(ZeroDivisionError):
            extract_features_series(values)
    else:
        actual = extract_features_series(values)
        assert actual["mean"] == pytest.approx(np.mean(values))
        assert actual["rms"] == pytest.approx(np.sqrt(np.mean(np.square(values))))
        assert actual["std"] == pytest.approx(np.std(values))
        assert actual["peak"] == max(abs(x) for x in values)


def test_dataframe_preserves_identifiers_and_measurement_type():
    metadata = dict(measurement_type="Vibration", device="M2", speed="50", condition="healthy", channel=2,
                    run_id="M2_50_healthy_1_0", severity=0)
    data = pd.DataFrame({"time": [0, 1], "5": [1.0, 3.0], "10": [-1.0, 1.0]})
    result = extract_features_dataframe(data, metadata)
    assert set(result.measurement_id) == {1, 2}
    assert set(result.channel) == {2}
    assert set(result.run_id) == {metadata["run_id"]}
    assert set(result.measurement_type) == {"Vibration"}


def test_feature_extraction_latency_under_250ms(record_property):
    data = pd.Series(np.sin(np.linspace(0, 100, 100_000)))
    started = time.perf_counter()
    extract_features_series(data)
    elapsed_ms = (time.perf_counter() - started) * 1000
    record_property("feature_extraction_100k_samples_ms", f"{elapsed_ms:.3f}")
    print(f"Feature extraction (100000 samples): {elapsed_ms:.3f} ms")
    assert elapsed_ms < 250, f"feature extraction took {elapsed_ms:.3f} ms"
