"""Transform synthetic telemetry and introduce controlled data quality issues."""

import numpy as np
import pandas as pd

from config.signals import (
    SIGNAL_DEFINITIONS,
    RAW_TELEMETRY_COLUMNS,
)

from config.settings import RANDOM_SEED

from config.data_quality import (
    SIGNAL_RETENTION_RATES,
    MISSING_RECORD_RATE,
    ABNORMAL_SOOT_DROP_COUNT,
    ABNORMAL_SOOT_INCREASE_COUNT,
    ABNORMAL_SOOT_DROP_RANGE_PP,
    ABNORMAL_SOOT_INCREASE_RANGE_PP,
    OSCILLATION_VEHICLE,
    OSCILLATION_EPISODE_COUNT,
    OSCILLATION_RECORDS_PER_EPISODE,
    OSCILLATION_LOW_RANGE_PCT,
    OSCILLATION_HIGH_RANGE_PCT,
    OSCILLATION_INTERVAL_RANGE_SEC,
    DUPLICATE_RECORD_RATE,
    SHUFFLE_RAW_RECORDS,
)

from config.simulation import (
    MIN_SOOT_PCT,
    MAX_SOOT_PCT,
)


def convert_to_raw_format(
    telemetry: pd.DataFrame,
) -> pd.DataFrame:
    """Convert wide telemetry into the standardized raw signal schema."""

    signal_columns = {
        "soot_load": "soot_load",
        "active_regeneration": "active_regeneration",
        "odometer": "odometer_mi",
        "raw_odometer": "odometer_mi",
        "engine_hours": "engine_hours",
    }

    signal_frames = []

    for signal, source_column in signal_columns.items():
        definition = SIGNAL_DEFINITIONS[signal]

        signal_df = telemetry[
            ["vehicle", "period", "datetime_utc"]
        ].copy()

        signal_df["signal"] = signal
        signal_df["diagnostic_id"] = definition.diagnostic_id

        signal_df["datetime_raw"] = (
            signal_df["datetime_utc"]
            .map(lambda timestamp: timestamp.isoformat())
        )

        # Restore source units for downstream preprocessing.
        signal_df["value"] = (
            telemetry[source_column].to_numpy()
            * definition.conversion_divisor
        )

        signal_df["unit"] = definition.raw_unit

        signal_frames.append(
            signal_df[list(RAW_TELEMETRY_COLUMNS)]
        )

    return (
        pd.concat(signal_frames, ignore_index=True)
        .sort_values(
            ["vehicle", "datetime_raw", "signal"]
        )
        .reset_index(drop=True)
    )
    
def apply_irregular_sampling(
    raw: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Simulate signal-specific sampling and random record loss."""

    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 2])
    )

    sampled_frames = []
    odometer_keys = None

    key_columns = [
        "vehicle",
        "period",
        "datetime_raw",
    ]

    for signal, retention_rate in SIGNAL_RETENTION_RATES.items():
        group = (
            raw.loc[raw["signal"] == signal]
            .sort_values(["vehicle", "datetime_raw"])
            .copy()
        )

        if signal == "raw_odometer":
            # Preserve matching timestamps for paired odometer signals.
            sampled = group.merge(
                odometer_keys,
                on=key_columns,
                how="inner",
                validate="one_to_one",
            )

        else:
            keep_mask = (
                rng.random(len(group)) < retention_rate
            )

            keep_mask &= (
                rng.random(len(group)) >= MISSING_RECORD_RATE
            )

            # Preserve exposure boundaries for each analysis period.
            boundaries = group.groupby(
                ["vehicle", "period"]
            )["datetime_raw"]

            protected = (
                group["datetime_raw"].eq(
                    boundaries.transform("min")
                )
                | group["datetime_raw"].eq(
                    boundaries.transform("max")
                )
            )

            if signal == "active_regeneration":
                previous_status = (
                    group.groupby("vehicle")["value"]
                    .shift()
                )

                next_status = (
                    group.groupby("vehicle")["value"]
                    .shift(-1)
                )

                # Retain observations around regeneration transitions.
                protected |= (
                    group["value"].ne(previous_status)
                    | group["value"].ne(next_status)
                )

            keep_mask |= protected.to_numpy()

            sampled = group.loc[keep_mask].copy()

            if signal == "odometer":
                odometer_keys = sampled[key_columns].copy()

        sampled_frames.append(sampled)

    return (
        pd.concat(sampled_frames, ignore_index=True)
        .sort_values(
            ["vehicle", "datetime_raw", "signal"]
        )
        .reset_index(drop=True)
    )

def inject_abnormal_soot_transitions(
    raw: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Inject isolated soot anomalies without changing underlying telemetry."""

    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 3])
    )

    result = raw.copy()

    soot = (
        result.loc[result["signal"] == "soot_load"]
        .sort_values(["vehicle", "datetime_raw"])
        .copy()
    )

    groups = soot.groupby(["vehicle", "period"])["value"]

    previous_value = groups.shift(1)
    next_value = groups.shift(-1)

    # Select stable observations away from period boundaries.
    stable_mask = (
        soot["value"].sub(previous_value).abs().le(2.0)
        & soot["value"].sub(next_value).abs().le(2.0)
    )

    selected_indices = set()

    scenarios = [
        (
            "drop",
            ABNORMAL_SOOT_DROP_COUNT,
            ABNORMAL_SOOT_DROP_RANGE_PP,
        ),
        (
            "increase",
            ABNORMAL_SOOT_INCREASE_COUNT,
            ABNORMAL_SOOT_INCREASE_RANGE_PP,
        ),
    ]

    for scenario, count, magnitude_range in scenarios:

        for _ in range(count):

            if scenario == "drop":
                eligible = (
                    soot["value"] - MIN_SOOT_PCT
                    >= magnitude_range[0]
                )
            else:
                eligible = (
                    MAX_SOOT_PCT - soot["value"]
                    >= magnitude_range[0]
                )

            candidates = soot.loc[
                stable_mask
                & eligible
                & ~soot.index.isin(selected_indices)
            ]

            if candidates.empty:
                raise ValueError(
                    f"No eligible observations for {scenario} anomaly."
                )

            index = rng.choice(candidates.index.to_numpy())
            original_value = float(result.at[index, "value"])

            magnitude = rng.uniform(*magnitude_range)

            if scenario == "drop":
                abnormal_value = max(
                    original_value - magnitude,
                    MIN_SOOT_PCT,
                )
            else:
                abnormal_value = min(
                    original_value + magnitude,
                    MAX_SOOT_PCT,
                )

            result.at[index, "value"] = round(
                abnormal_value,
                2,
            )

            # Keep neighboring observations unchanged.
            position = soot.index.get_loc(index)

            selected_indices.update(
                soot.index[
                    max(0, position - 1):position + 2
                ]
            )

    return result

def inject_soot_oscillation(
    raw: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Inject short episodes of repeated abnormal soot transitions."""

    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 5])
    )

    soot = raw.loc[
        raw["vehicle"].eq(OSCILLATION_VEHICLE)
        & raw["signal"].eq("soot_load")
    ].copy()

    soot["timestamp"] = pd.to_datetime(
        soot["datetime_raw"],
        format="mixed",
        utc=True,
    )

    soot = soot.sort_values("timestamp")

    groups = soot.groupby("period")

    next_timestamp = groups["timestamp"].shift(-1)
    next_value = groups["value"].shift(-1)

    gap_seconds = (
        next_timestamp - soot["timestamp"]
    ).dt.total_seconds()

    max_episode_duration = (
        OSCILLATION_RECORDS_PER_EPISODE
        * OSCILLATION_INTERVAL_RANGE_SEC[1]
    )

    # Select stable operating intervals with sufficient time coverage.
    candidates = soot.loc[
        soot["value"].between(*OSCILLATION_LOW_RANGE_PCT)
        & soot["value"].sub(next_value).abs().le(2.0)
        & gap_seconds.gt(max_episode_duration + 1)
        & gap_seconds.le(600)
    ]

    if len(candidates) < OSCILLATION_EPISODE_COUNT:
        raise ValueError(
            "Insufficient eligible intervals for soot oscillation."
        )

    selected_indices = rng.choice(
        candidates.index.to_numpy(),
        size=OSCILLATION_EPISODE_COUNT,
        replace=False,
    )

    injected_records = []

    for index in selected_indices:
        anchor = candidates.loc[index]

        intervals = rng.uniform(
            *OSCILLATION_INTERVAL_RANGE_SEC,
            size=OSCILLATION_RECORDS_PER_EPISODE,
        )

        elapsed_seconds = np.cumsum(intervals)

        for position, elapsed in enumerate(elapsed_seconds):

            value_range = (
                OSCILLATION_HIGH_RANGE_PCT
                if position % 2 == 0
                else OSCILLATION_LOW_RANGE_PCT
            )

            timestamp = (
                anchor["timestamp"]
                + pd.to_timedelta(elapsed, unit="s")
            )

            record = anchor[
                list(RAW_TELEMETRY_COLUMNS)
            ].to_dict()

            record["datetime_raw"] = timestamp.isoformat()
            record["value"] = round(
                rng.uniform(*value_range),
                2,
            )

            injected_records.append(record)

    return pd.concat(
        [
            raw,
            pd.DataFrame(
                injected_records,
                columns=RAW_TELEMETRY_COLUMNS,
            ),
        ],
        ignore_index=True,
    )
    
def inject_duplicates_and_shuffle(
    raw: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Simulate duplicate ingestion and unordered raw records."""

    rng = np.random.default_rng(
        np.random.SeedSequence([seed, 4])
    )

    duplicate_count = int(
        len(raw) * DUPLICATE_RECORD_RATE
    )

    duplicate_indices = rng.choice(
        len(raw),
        size=duplicate_count,
        replace=False,
    )

    duplicates = raw.iloc[duplicate_indices].copy()

    result = pd.concat(
        [raw, duplicates],
        ignore_index=True,
    )

    # Simulate records arriving outside chronological order.
    if SHUFFLE_RAW_RECORDS:
        result = result.iloc[
            rng.permutation(len(result))
        ]

    return result.reset_index(drop=True)

def generate_raw_telemetry(
    telemetry: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Build raw telemetry with controlled data quality issues."""

    raw = convert_to_raw_format(telemetry)

    raw = apply_irregular_sampling(raw, seed=seed)

    raw = inject_abnormal_soot_transitions(raw, seed=seed)

    raw = inject_soot_oscillation(raw, seed=seed)

    raw = inject_duplicates_and_shuffle(raw, seed=seed)

    return raw