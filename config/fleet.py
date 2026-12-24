"""Operating profiles for the synthetic commercial vehicle fleet."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleProfile:
    """Baseline operating characteristics of a simulated vehicle."""

    operating_profile: str
    daily_distance_range_mi: tuple[float, float]
    daily_engine_hours_range: tuple[float, float]
    initial_odometer_mi: float
    initial_engine_hours: float
    initial_soot_pct: float


FLEET_PROFILES: dict[str, VehicleProfile] = {
    "TRUCK_001": VehicleProfile(
        operating_profile="Urban Delivery",
        daily_distance_range_mi=(80, 140),
        daily_engine_hours_range=(5, 8),
        initial_odometer_mi=120_000,
        initial_engine_hours=6_000,
        initial_soot_pct=45.0,
    ),
    "TRUCK_002": VehicleProfile(
        operating_profile="Regional Haul",
        daily_distance_range_mi=(150, 250),
        daily_engine_hours_range=(6, 9),
        initial_odometer_mi=230_000,
        initial_engine_hours=9_000,
        initial_soot_pct=60.0,
    ),
    "TRUCK_003": VehicleProfile(
        operating_profile="Long Haul",
        daily_distance_range_mi=(300, 450),
        daily_engine_hours_range=(8, 10),
        initial_odometer_mi=350_000,
        initial_engine_hours=12_000,
        initial_soot_pct=35.0,
    ),
}