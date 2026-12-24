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