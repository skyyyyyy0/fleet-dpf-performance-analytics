"""Generate reproducible synthetic fleet telemetry for DPF analysis."""

import logging

import numpy as np
import pandas as pd

from config.fleet import FLEET_PROFILES, VehicleProfile
from config.settings import (
    ANALYSIS_PERIODS,
    LOCAL_TZ,
    RANDOM_SEED,
    TARGET_VEHICLES,
)

from config.simulation import (
    SOOT_PROFILES,
    ACCUMULATION_NOISE_RANGE,
    SOOT_STABILITY_PROBABILITY,
    PASSIVE_REGEN_MIN_SOOT_PCT,
    PASSIVE_REGEN_DROP_RANGE_PP,
    PASSIVE_REGEN_DURATION_RANGE_MIN,
    ACTIVE_REGEN_DURATION_RANGE_MIN,
    MIN_SOOT_PCT,
    MAX_SOOT_PCT,
    OPERATING_FACTOR_RANGE,
    OPERATING_SEGMENT_RANGE_MIN,
    REGENERATION_NOISE_RANGE,
)


logger = logging.getLogger(__name__)

SAMPLING_INTERVAL_MIN = 5
MAX_AVERAGE_SPEED_MPH = 65.0


def generate_operating_day(
    vehicle: str,
    period: str,
    date: pd.Timestamp,
    profile: VehicleProfile,
    odometer_mi: float,
    engine_hours: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Simulate a daily operating schedule and cumulative measurements."""

    daily_distance = rng.uniform(
        *profile.daily_distance_range_mi
    )

    daily_hours = rng.uniform(
        *profile.daily_engine_hours_range
    )

    # Constrain operating distance to a plausible average speed.
    daily_distance = min(
        daily_distance,
        daily_hours * MAX_AVERAGE_SPEED_MPH,
    )

    start_time = date + pd.Timedelta(
        hours=int(rng.integers(6, 9))
    )

    duration_min = daily_hours * 60

    elapsed_min = np.append(
        np.arange(
            0,
            duration_min,
            SAMPLING_INTERVAL_MIN,
        ),
        duration_min,
    )

    timestamps = start_time + pd.to_timedelta(
        elapsed_min,
        unit="min",
    )

    interval_hours = np.diff(
        elapsed_min,
        prepend=0,
    ) / 60

    # Vary distance across intervals while preserving daily mileage.
    distance_weights = (
        interval_hours
        * rng.uniform(0.5, 1.5, len(timestamps))
    )

    distance_increments = (
        daily_distance
        * distance_weights
        / distance_weights.sum()
    )

    return pd.DataFrame({
        "vehicle": vehicle,
        "period": period,
        "datetime_local": timestamps,
        "distance_increment_mi": distance_increments,
        "engine_hours_increment": interval_hours,
        "odometer_mi": (
            odometer_mi
            + np.cumsum(distance_increments)
        ),
        "engine_hours": (
            engine_hours
            + np.cumsum(interval_hours)
        ),
    })


def generate_fleet_telemetry(
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Generate continuous operating histories across analysis periods."""

    rng = np.random.default_rng(seed)
    daily_frames = []

    for vehicle in TARGET_VEHICLES:
        profile = FLEET_PROFILES[vehicle]

        odometer_mi = profile.initial_odometer_mi
        engine_hours = profile.initial_engine_hours

        for period, (start, end) in sorted(
            ANALYSIS_PERIODS.items(),
            key=lambda item: item[1][0],
        ):
            dates = pd.date_range(
                start=start.date(),
                end=end.date(),
                freq="D",
                inclusive="left",
                tz=LOCAL_TZ,
            )

            for date in dates:

                # Model weekday commercial fleet operations.
                if date.weekday() >= 5:
                    continue

                daily_df = generate_operating_day(
                    vehicle=vehicle,
                    period=period,
                    date=date,
                    profile=profile,
                    odometer_mi=odometer_mi,
                    engine_hours=engine_hours,
                    rng=rng,
                )

                daily_frames.append(daily_df)

                # Carry cumulative measurements into the next day.
                odometer_mi = daily_df["odometer_mi"].iloc[-1]
                engine_hours = daily_df["engine_hours"].iloc[-1]

    telemetry = pd.concat(
        daily_frames,
        ignore_index=True,
    )

    telemetry["datetime_utc"] = (
        telemetry["datetime_local"]
        .dt.tz_convert("UTC")
    )

    return telemetry.sort_values(
        ["vehicle", "datetime_utc"]
    ).reset_index(drop=True)

def scale_probability(
    probability: float,
    elapsed_min: float,
) -> float:
    """Adjust event probability to the operating interval duration."""

    return 1 - (1 - probability) ** (
        elapsed_min / SAMPLING_INTERVAL_MIN
    )

def simulate_soot_behavior(
    telemetry: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Simulate soot behavior under varying operating conditions."""

    vehicle_frames = []

    for vehicle_index, (vehicle, group) in enumerate(
        telemetry.groupby("vehicle", sort=True)
    ):
        rng = np.random.default_rng(
            np.random.SeedSequence([seed, 1, vehicle_index])
        )

        group = group.sort_values("datetime_utc").copy()

        profile = SOOT_PROFILES[vehicle]
        soot_pct = FLEET_PROFILES[vehicle].initial_soot_pct

        active_trigger = rng.uniform(
            *profile.active_regen_trigger_range
        )

        operating_factor = 1.0
        operating_remaining_min = 0.0

        regen_type = None
        regen_remaining_min = 0.0
        regen_target_pct = soot_pct

        soot_values = []
        regen_statuses = []

        for row in group.itertuples(index=False):
            elapsed_min = row.engine_hours_increment * 60
            active_status = 0

            if elapsed_min > 0:

                # Maintain operating conditions across consecutive intervals.
                if operating_remaining_min <= 0:
                    operating_factor = rng.uniform(
                        *OPERATING_FACTOR_RANGE
                    )

                    operating_remaining_min = rng.uniform(
                        *OPERATING_SEGMENT_RANGE_MIN
                    )

                operating_remaining_min -= elapsed_min

                if regen_type is not None:
                    active_status = int(regen_type == "active")

                    regen_minutes = min(
                        elapsed_min,
                        regen_remaining_min,
                    )

                    remaining_drop = max(
                        soot_pct - regen_target_pct,
                        0.0,
                    )

                    # Vary the reduction rate while preserving the target.
                    reduction = (
                        remaining_drop
                        * regen_minutes
                        / regen_remaining_min
                        * rng.uniform(*REGENERATION_NOISE_RANGE)
                    )

                    soot_pct -= min(
                        reduction,
                        remaining_drop,
                    )

                    regen_remaining_min -= regen_minutes

                    if regen_remaining_min <= 1e-8:
                        soot_pct = regen_target_pct

                        if regen_type == "active":
                            active_trigger = rng.uniform(
                                *profile.active_regen_trigger_range
                            )

                        regen_type = None
                        regen_remaining_min = 0.0

                else:
                    accumulation = (
                        row.distance_increment_mi
                        * profile.accumulation_pp_per_mile
                        + row.engine_hours_increment
                        * profile.accumulation_pp_per_hour
                    )

                    accumulation *= (
                        operating_factor
                        * rng.uniform(*ACCUMULATION_NOISE_RANGE)
                    )

                    if row.period == "after":
                        accumulation *= (
                            profile.post_installation_multiplier
                        )

                    if rng.random() >= scale_probability(
                        SOOT_STABILITY_PROBABILITY,
                        elapsed_min,
                    ):
                        soot_pct += accumulation

                    soot_pct = min(soot_pct, MAX_SOOT_PCT)

                    active_probability = (
                        profile.active_regen_probability_after
                        if row.period == "after"
                        else profile.active_regen_probability_before
                    )

                    if (
                        profile.active_regen_enabled
                        and soot_pct >= active_trigger
                        and rng.random() < scale_probability(
                            active_probability,
                            elapsed_min,
                        )
                    ):
                        regen_type = "active"

                        regen_remaining_min = rng.uniform(
                            *ACTIVE_REGEN_DURATION_RANGE_MIN
                        )

                        regen_target_pct = rng.uniform(
                            *profile.active_regen_target_range
                        )

                        active_status = 1

                    elif (
                        soot_pct >= PASSIVE_REGEN_MIN_SOOT_PCT
                        and rng.random() < scale_probability(
                            profile.passive_regen_probability,
                            elapsed_min,
                        )
                    ):
                        regen_type = "passive"

                        regen_remaining_min = rng.uniform(
                            *PASSIVE_REGEN_DURATION_RANGE_MIN
                        )

                        soot_drop = rng.uniform(
                            *PASSIVE_REGEN_DROP_RANGE_PP
                        )

                        regen_target_pct = max(
                            soot_pct - soot_drop,
                            MIN_SOOT_PCT,
                        )

            soot_pct = float(
                np.clip(
                    soot_pct,
                    MIN_SOOT_PCT,
                    MAX_SOOT_PCT,
                )
            )

            soot_values.append(round(soot_pct, 2))
            regen_statuses.append(active_status)

        group["soot_load"] = soot_values
        group["active_regeneration"] = regen_statuses

        vehicle_frames.append(group)

    return (
        pd.concat(vehicle_frames, ignore_index=True)
        .sort_values(["vehicle", "datetime_utc"])
        .reset_index(drop=True)
    )