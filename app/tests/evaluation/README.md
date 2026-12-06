# Chapter 5.2 evaluation suite

## Scope

The suite is located beside the existing application tests and split into `unit/`, `integration/`, and `performance/`. It imports production functions, FastAPI and ORM models. The database relationship test uses a read-only session to the configured PostgreSQL database and a run ID already present there. It issues only SELECT queries; the session is marked read-only. API tests use the production app through TestClient.

## PostgreSQL setup

The configured server was not listening on port 5432 when last checked. Start the existing PostgreSQL service/cluster and confirm the credentials in `app/core/config.py` connect. The read-only database checks use three known healthy run IDs at the 50 setpoint (`M2_50_healthy_1_0`, `M2_50_healthy_2_0`, and `M2_50_healthy_3_0`). The fixture uses the configured connection and enforces read-only transaction characteristics.

## Run

From the repository root:

```powershell
python -m pytest app/tests/evaluation -q --junitxml=app/tests/evaluation/results/junit.xml *> app/tests/evaluation/results/pytest.log
```

The feature extraction performance check measures one 100,000-sample input. Scoring measures 1,000 production `compare_feature` calls. Each has a 250 ms threshold. The console prints actual elapsed milliseconds; JUnit XML also stores them as test properties. Preserve both artifacts with host/runtime details (CPU, OS, Python version) in the dissertation record. Legacy tests may query the configured application database and dataset.

## Results and limitations

`results/summary.md` reports only observed results; no participant responses are prefilled. Ignition end-to-end testing needs an Ignition instance/client and protocol or consumer contract not present in this repository. The run ID parser does not define strict handling for all malformed inputs; skipped cases are documented in the test. Empty feature series currently raises `ZeroDivisionError`. Performance is environment dependent.
