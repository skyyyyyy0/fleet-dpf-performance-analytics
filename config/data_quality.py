"""Configuration for synthetic telemetry data quality scenarios."""

# Signal-specific observation retention rates
SIGNAL_RETENTION_RATES: dict[str, float] = {
    "soot_load": 0.65,
    "active_regeneration": 0.90,
    "odometer": 0.95,
    "raw_odometer": 0.95,
    "engine_hours": 0.75,
}

# Random record loss after signal sampling
MISSING_RECORD_RATE = 0.01

# Exact duplicate records
DUPLICATE_RECORD_RATE = 0.03

# Abnormal soot transitions
ABNORMAL_SOOT_DROP_COUNT = 3
ABNORMAL_SOOT_INCREASE_COUNT = 3

ABNORMAL_SOOT_DROP_RANGE_PP = (40.0, 100.0)
ABNORMAL_SOOT_INCREASE_RANGE_PP = (30.0, 60.0)

# Raw record ordering
SHUFFLE_RAW_RECORDS = True

# Repeated soot oscillation scenarios
OSCILLATION_VEHICLE = "TRUCK_002"
OSCILLATION_EPISODE_COUNT = 3
OSCILLATION_RECORDS_PER_EPISODE = 20

OSCILLATION_LOW_RANGE_PCT = (85.0, 95.0)
OSCILLATION_HIGH_RANGE_PCT = (115.0, 125.0)

OSCILLATION_INTERVAL_RANGE_SEC = (0.5, 2.0)