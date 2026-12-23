"""Central configuration for the fleet DPF performance analytics project."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
SYNTHETIC_DATA_DIR = DATA_DIR / "synthetic"
RAW_DATA_DIR = SYNTHETIC_DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

OUTPUT_DIR = PROJECT_ROOT / "outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"
TABLE_DIR = OUTPUT_DIR / "tables"

DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
LOG_DIR = PROJECT_ROOT / "logs"


# Mapping paths
VEHICLE_MAPPING_PATH = SYNTHETIC_DATA_DIR / "vehicle_mapping.csv"
DIAGNOSTIC_MAPPING_PATH = SYNTHETIC_DATA_DIR / "diagnostic_mapping.csv"


# Vehicle configuration
LOCAL_TZ = ZoneInfo("America/New_York")

TARGET_VEHICLES = (
    "TRUCK_001",
    "TRUCK_002",
    "TRUCK_003",
)


# Analysis periods (start inclusive, end exclusive)
ANALYSIS_PERIODS: dict[str, tuple[datetime, datetime]] = {
    "before": (
        datetime(2025, 3, 1, tzinfo=LOCAL_TZ),
        datetime(2025, 3, 29, tzinfo=LOCAL_TZ),
    ),
    "after": (
        datetime(2025, 3, 29, tzinfo=LOCAL_TZ),
        datetime(2025, 4, 26, tzinfo=LOCAL_TZ),
    ),
}


# Synthetic data settings
RANDOM_SEED = 42
DATA_SOURCE = "synthetic"