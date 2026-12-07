import pandas as pd
from sqlalchemy import select
from app.database.connection import SessionLocal
from app.models.database.orm_models import ProcessMeasurement

# Script to load measurement data during init phase...
# 0 PROCESS MEASUREMENT SCRIPT - run it to populate the process_measurements table...

# Read the overview CSV into a dataframe.
overview_path = "../data/raw/measurement_raw_overview.csv"
process_dataframe = pd.read_csv(overview_path)

# Add each process measurement if its run_id is not already in the database.
with SessionLocal() as session:
    for row in process_dataframe.itertuples(index=False):
        existing_run = session.scalar(
            select(ProcessMeasurement).where(ProcessMeasurement.run_id == row.run_id))

        if existing_run:
            print(f"Run already exists, skipping: {row.run_id}")
            continue

        process_measurement = ProcessMeasurement(
            run_id=row.run_id,
            setup=row.setup.strip(),
            condition_desc=row.failure_desc.strip(),
            severity=int(row.severity),
            speed_sp=int(row.speed_sp),
            speed_rpm=int(row.speed_rpm),
            pressure=float(row.pressure),
            flow=float(row.flow))
        session.add(process_measurement)
        print(f"Added process measurement: {row.run_id}")

    session.commit()
