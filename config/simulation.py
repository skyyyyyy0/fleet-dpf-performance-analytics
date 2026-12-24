"""Simulation parameters for soot accumulation and regeneration."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SootProfile:
    """Vehicle-specific soot accumulation and regeneration parameters."""

    accumulation_pp_per_mile: float
    accumulation_pp_per_hour: float
    passive_regen_probability: float
    post_installation_multiplier: float
    active_regen_trigger_range: tuple[float, float]
    active_regen_probability_before: float
    active_regen_probability_after: float
    active_regen_target_range: tuple[float, float]
    active_regen_enabled: bool = True


SOOT_PROFILES: dict[str, SootProfile] = {
    "TRUCK_001": SootProfile(
        accumulation_pp_per_mile=0.10,
        accumulation_pp_per_hour=1.2,
        passive_regen_probability=0.012,
        post_installation_multiplier=0.85,
        active_regen_trigger_range=(110.0, 135.0),
        active_regen_probability_before=0.005,
        active_regen_probability_after=0.030,
        active_regen_target_range=(30.0, 65.0),
    ),
    "TRUCK_002": SootProfile(
        accumulation_pp_per_mile=0.08,
        accumulation_pp_per_hour=1.0,
        passive_regen_probability=0.018,
        post_installation_multiplier=1.00,
        active_regen_trigger_range=(100.0, 130.0),
        active_regen_probability_before=0.0,
        active_regen_probability_after=0.0,
        active_regen_target_range=(30.0, 65.0),
        active_regen_enabled=False,
    ),
    "TRUCK_003": SootProfile(
        accumulation_pp_per_mile=0.07,
        accumulation_pp_per_hour=0.8,
        passive_regen_probability=0.018,
        post_installation_multiplier=0.90,
        active_regen_trigger_range=(85.0, 115.0),
        active_regen_probability_before=0.0,
        active_regen_probability_after=0.060,
        active_regen_target_range=(40.0, 70.0),
    ),
}

# Soot accumulation variability
ACCUMULATION_NOISE_RANGE = (0.3, 1.7)
SOOT_STABILITY_PROBABILITY = 0.15

OPERATING_FACTOR_RANGE = (0.3, 1.7)
OPERATING_SEGMENT_RANGE_MIN = (20.0, 90.0)

# Regeneration rate variability
REGENERATION_NOISE_RANGE = (0.4, 1.6)

# Passive regeneration
PASSIVE_REGEN_MIN_SOOT_PCT = 65.0
PASSIVE_REGEN_DROP_RANGE_PP = (5.0, 25.0)
PASSIVE_REGEN_DURATION_RANGE_MIN = (10.0, 45.0)

# Active regeneration
ACTIVE_REGEN_DURATION_RANGE_MIN = (20.0, 60.0)

# Simulated soot load boundaries
MIN_SOOT_PCT = 0.0
MAX_SOOT_PCT = 150.0