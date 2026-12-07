# Centrifugal Pump Digital Twin Backend

Python backend for processing experimental centrifugal pump measurements, comparing runs with healthy operating references, and replaying recorded runs through an HTTP API. The repository contains a FastAPI service, PostgreSQL persistence, data processing and baseline scripts, and a prototype fault classifier.

This checkout is the backend only. It does not contain an Ignition Perspective project or a live sensor acquisition driver.

## How to Run the Backend

### Requirements

- Python 3.x
- PostgreSQL
- The experimental dataset

### Setup

1. Clone the repository and open it in your IDE.
2. Create a virtual environment and install dependencies from `requirements.txt`.
3. In `app/core/config.py`, set `PG_DATABASE_URL` and `DATASET_ROOT`.
4. Create the PostgreSQL database.
5. Run `alembic upgrade head` from the repository root.

### Populate the database

Run these scripts from the IDE, in order:

1. `app/scripts/0_seed_process_measurements.py` — imports process metadata from the overview CSV included in the project. Set this script's IDE working directory to `app/scripts`.
2. `app/scripts/1_process_raw_data.py` — processes Electric and Vibration CSVs for Motor-2, excluding `healthy noise`.
3. `app/scripts/2_process_healthy_data.py` — creates healthy feature summaries.
4. `app/scripts/3_create_healthy_baseline.py` — creates setpoint baselines.

### Start the backend

Run `app/main.py` from the IDE. The API is available at `http://127.0.0.1:8000`; interactive documentation is at `http://127.0.0.1:8000/docs`.

## What it does

- Loads electrical and vibration CSV recordings from a local dataset tree.
- Parses run metadata from the dataset path and validates input files.
- Extracts mean, RMS, standard deviation, and peak features, then stores measurements in PostgreSQL.
- Builds per-run healthy summaries and speed-setpoint baselines.
- Compares a run against healthy data using a leave-one-healthy-run-out deviation envelope.
- Replays stored run data through endpoints intended for a monitoring client. Replay supports start, pause, resume, stop, fault injection, and fault reversion.
- Includes a sensor-specific classifier implementation and training scripts. The runtime looks for model artifacts under `app/models/classification/classifier_models/`; the checked-in training artifacts are under `training_script/models/`, so copy or configure artifacts in the runtime location before expecting classifier predictions.

## Requirements

- Python 3.10 or later (the code uses modern type-union syntax).
- PostgreSQL, with a database and user configured for the application.
- The experimental dataset, stored in the directory structure expected by `app/ingestion/metadata_parser.py`.
- Git, if cloning the repository.

Install Python dependencies in a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Then install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Configuration

Database and dataset settings are currently defined as class attributes in `app/core/config.py` (`Config.PG_DATABASE_URL` and `Config.DATASET_ROOT`). They are not currently read from environment variables or a `.env` file. Edit these values for your local PostgreSQL database and dataset before running database-backed features. Keep local credentials out of version control; `app/core/*.py` is ignored by this repository's `.gitignore`.

The data loader expects paths relative to `DATASET_ROOT`. Script 1 currently selects Motor-2, skips folders named `healthy noise`, and processes other condition folders it finds for both sensor types. The metadata parser expects path components in this order:

```text
<measurement type>/<device>/<speed>/<condition>/<CSV file>
```

Run IDs are derived from the device, speed, condition, and severity encoded in that path. The folder names need to match the process metadata run IDs for ingestion to find their process records.

## Database setup

Create the PostgreSQL database and user referenced by `Config.PG_DATABASE_URL`, then apply the Alembic migrations from the repository root:

```bash
alembic upgrade head
```

The ORM includes process measurements, electrical and vibration feature measurements, and healthy baseline tables. The repository's migration history is under `alembic/versions/`.

## Run the API

From the repository root, start the development server:

```bash
python -m uvicorn app.main:app --reload
```

The service listens at `http://127.0.0.1:8000` by default. Interactive API documentation is at `http://127.0.0.1:8000/docs`; `/` returns a greeting and `/health` returns a basic process health response. The health route does not check PostgreSQL connectivity.

### Implemented endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/measurements/{run_id}/validation` | Compare stored run features with the healthy reference and summarize the result. |
| GET | `/api/replay/{run_id}` | Get the state of an active replay session. |
| POST | `/api/replay/{run_id}/start` | Start or restart replay for a stored run. |
| POST | `/api/replay/{run_id}/pause` | Pause an active replay. |
| POST | `/api/replay/{run_id}/resume` | Resume replay. |
| POST | `/api/replay/{run_id}/stop` | Stop replay. |
| POST | `/api/replay/{run_id}/inject-fault/{fault_id}` | Replace replay data with a stored fault run. |
| POST | `/api/replay/{run_id}/revert-fault` | Restore the original replay data. |

Replay state is held in process memory, so it is not shared across multiple server workers and is lost when the process exits. The API source is `app/api/routes/main_functions.py`.

## Process experimental data

The three scripts in `app/scripts/` represent the intended processing stages:

1. `1_process_raw_data.py` processes selected raw CSV folders and saves extracted features. Edit its target folder and path selections before running; its pipeline call is currently commented out.
2. `2_process_healthy_data.py` computes per-run healthy feature summaries for the configured healthy run IDs and speed setpoint.
3. `3_create_healthy_baseline.py` builds the healthy setpoint baseline for selected speeds.

Run the scripts directly from the repository root:

```bash
python app/scripts/2_process_healthy_data.py
python app/scripts/3_create_healthy_baseline.py
```

The raw-data script can likewise be invoked with `python app/scripts/1_process_raw_data.py` after editing its selections and enabling the pipeline call. These operations write to the configured PostgreSQL database; make sure the intended database is selected before running them.

## Fault classifier

`app/models/classification/classify_run.py` provides database-backed prediction for a run and speed setpoint. It expects model files named `electric_speed_<speed>_fault_classifier.joblib` and `vibration_speed_<speed>_fault_classifier.joblib` in `app/models/classification/classifier_models/`. The supplied training script is `app/models/classification/training_script/train_fault_classifier_v2.py`; its artifacts are currently stored in the sibling `models/` directory. The API replay service invokes the classifier after replay cycles, but unavailable model files or data can prevent predictions. Classifier probabilities are documented by the implementation as uncalibrated model probabilities.

## Tests and evaluation

Tests are under `app/tests/`, not a top-level `tests/` directory. The evaluation suite is split into unit, integration, and performance tests. Run it from the repository root:

```bash
python -m pytest app/tests/evaluation -q
```

The database integrity integration fixture connects to the configured PostgreSQL database and expects known healthy run records; configure the database and data before running database-dependent checks. To create a JUnit report, choose an output path, for example:

```bash
python -m pytest app/tests/evaluation -q --junitxml=app/tests/evaluation/junit.xml
```

The performance checks include local timing thresholds, so results depend on the machine and Python environment. Older development tests are in `app/tests/development_phase_1/` and may also rely on local database data.

## Repository layout

```text
app/
  api/                  FastAPI routes and response schemas
  core/config.py        Local database and dataset settings
  database/             SQLAlchemy engine and base
  ingestion/             CSV loading, metadata parsing, validation
  models/                ORM models, validation, replay, classification
  processing/            Feature and baseline pipelines
  repositories/          Database queries and persistence
  scripts/               Staged data processing scripts
  services/              Validation and replay orchestration
  tests/                 Development and evaluation tests
alembic/                 PostgreSQL schema migrations
requirements.txt
```

## Current scope and limitations

- The demonstrator replays recorded experiments; it does not acquire measurements from a physical pump.
- Electrical and vibration features are processed and compared as separate sensor groups.
- Healthy references and classifier labels depend on the experimental runs available in the database and dataset.
- Replay controllers are in-memory and intended for a single backend process.
- Ignition Perspective integration is not included in this repository; a client can connect to the HTTP endpoints above.
- This is a research demonstrator, not an industrial protection or safety system.
