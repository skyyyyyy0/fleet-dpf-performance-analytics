"""Simulation parameters for soot accumulation and regeneration."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SootProfile:
    """Vehicle-specific soot accumulation and regeneration parameters."""

    accumulation_pp_per_mile: float
    accumulation_pp_per_hour: float
    passive_regen_probability: float
    post_installation_multiplier: float


SOOT_PROFILES: dict[str, SootProfile] = {
    "TRUCK_001": SootProfile(
        accumulation_pp_per_mile=0.12,
        accumulation_pp_per_hour=1.5,
        passive_regen_probability=0.005,
        post_installation_multiplier=0.85,
    ),
    "TRUCK_002": SootProfile(
        accumulation_pp_per_mile=0.09,
        accumulation_pp_per_hour=1.2,
        passive_regen_probability=0.010,
        post_installation_multiplier=1.00,
    ),
    "TRUCK_003": SootProfile(
        accumulation_pp_per_mile=0.07,
        accumulation_pp_per_hour=0.8,
        passive_regen_probability=0.020,
        post_installation_multiplier=0.90,
    ),
}


# Soot accumulation variability
ACCUMULATION_NOISE_RANGE = (0.8, 1.2)

# Passive regeneration
PASSIVE_REGEN_MIN_SOOT_PCT = 40.0
PASSIVE_REGEN_DROP_RANGE_PP = (5.0, 15.0)

# Active regeneration
ACTIVE_REGEN_TRIGGER_PCT = 100.0
ACTIVE_REGEN_TARGET_PCT = 20.0
ACTIVE_REGEN_DURATION_MIN = 30.0

# Simulated soot load boundaries
MIN_SOOT_PCT = 0.0
MAX_SOOT_PCT = 150.0