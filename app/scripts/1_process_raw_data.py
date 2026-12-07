from app.core.config import Config
from app.processing.raw_data_pipeline import pipeline

# 1 RAW DATA PROCESSING SCRIPT - run it to populate electric_measurements and vibration_measurements
# Find each speed folder, then process its condition folders.
# This includes both Electric and Vibration data.

for measurement_type in Config.DATASET_ROOT.iterdir():
    if not measurement_type.is_dir():
        continue
    for device in measurement_type.iterdir():
        if not device.is_dir() or device.name.lower() != "motor-2":
            continue
        for speed in device.iterdir():
            if not speed.is_dir():
                continue
            conditions = []
            for condition in speed.iterdir():
                if (condition.is_dir()
                        and condition.name.lower() != "healthy noise"
                        and list(condition.glob("*.csv"))):
                    conditions.append(condition.name)
            if conditions:
                folder_path = speed.relative_to(Config.DATASET_ROOT).as_posix() + "/"
                print(f"Processing {folder_path}")
                pipeline(folder_path, conditions)
