"""Clean and transform synthetic telemetry for DPF performance analysis."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from config.settings import (
    ANALYSIS_PERIODS,
    LOCAL_TZ,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    TARGET_VEHICLES,
)
from config.signals import RAW_TELEMETRY_COLUMNS, SIGNAL_DEFINITIONS

logger = logging.getLogger(__name__)

ODOMETER_TOLERANCE_MI = 1e-6


def load_raw_data(file_path: Path | None = None) -> pd.DataFrame:
    """Load raw telemetry and validate the required schema."""
    if file_path is None:
        file_path = RAW_DATA_DIR / "raw_telemetry_synthetic.csv"

    df = pd.read_csv(file_path)

    missing_columns = set(RAW_TELEMETRY_COLUMNS) - set(df.columns)

    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    if df.empty:
        raise ValueError("Raw telemetry data is empty.")

    df = df[list(RAW_TELEMETRY_COLUMNS)].copy()

    logger.info("Loaded raw telemetry: %d rows, %d columns.", *df.shape)

    return df


def standardize_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize timestamps to UTC and local time."""
    df = df.copy()

    df["datetime_utc"] = pd.to_datetime(
        df["datetime_raw"],
        format="mixed",
        utc=True,
        errors="coerce",
    )

    invalid_count = df["datetime_utc"].isna().sum()

    if invalid_count:
        raise ValueError(f"Invalid timestamps: {invalid_count}")

    # Use local time for calendar-based analysis and UTC for alignment.
    df["datetime_local"] = df["datetime_utc"].dt.tz_convert(LOCAL_TZ)

    return df.sort_values(
        ["vehicle", "datetime_utc", "signal"]
    ).reset_index(drop=True)


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicate observations and validate data integrity."""
    df = df.copy()
    initial_count = len(df)

    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    missing_count = df.isna().any(axis=1).sum()

    if missing_count:
        raise ValueError(f"Invalid or missing records: {missing_count}")

    if not np.isfinite(df["value"]).all():
        raise ValueError("Non-finite telemetry values detected.")

    unknown_vehicles = set(df["vehicle"]) - set(TARGET_VEHICLES)
    unknown_periods = set(df["period"]) - set(ANALYSIS_PERIODS)
    unknown_signals = set(df["signal"]) - set(SIGNAL_DEFINITIONS)

    if unknown_vehicles:
        raise ValueError(f"Unknown vehicles: {sorted(unknown_vehicles)}")

    if unknown_periods:
        raise ValueError(f"Unknown periods: {sorted(unknown_periods)}")

    if unknown_signals:
        raise ValueError(f"Unknown signals: {sorted(unknown_signals)}")

    duplicate_keys = [
        "vehicle",
        "period",
        "signal",
        "diagnostic_id",
        "datetime_utc",
        "value",
        "unit",
    ]

    df = df.drop_duplicates(subset=duplicate_keys).reset_index(drop=True)

    observation_keys = ["vehicle", "signal", "datetime_utc"]

    conflicting_count = df.duplicated(
        subset=observation_keys,
        keep=False,
    ).sum()

    # Stop processing rather than arbitrarily selecting conflicting values.
    if conflicting_count:
        raise ValueError(f"Conflicting observations: {conflicting_count}")

    # Preserve soot anomalies for downstream investigation.
    logger.info(
        "Data cleaning: %d duplicates removed, %d records retained.",
        initial_count - len(df),
        len(df),
    )

    return df


def enforce_period_boundaries(df: pd.DataFrame) -> pd.DataFrame:
    """Restrict telemetry to the configured analysis periods."""
    initial_count = len(df)
    valid_mask = pd.Series(False, index=df.index)

    for period, (start, end) in ANALYSIS_PERIODS.items():
        # Half-open intervals prevent overlap between adjacent periods.
        valid_mask |= (
            df["period"].eq(period)
            & df["datetime_local"].ge(start)
            & df["datetime_local"].lt(end)
        )

    df = df.loc[valid_mask].reset_index(drop=True)

    if df.empty:
        raise ValueError("No records within the configured analysis periods.")

    logger.info(
        "Period filtering: %d out-of-period records removed.",
        initial_count - len(df),
    )

    return df


def convert_units(df: pd.DataFrame) -> pd.DataFrame:
    """Convert raw measurements using centralized signal definitions."""
    df = df.copy()

    df["value_converted"] = df["value"].astype(float)
    df["unit_converted"] = df["unit"].astype(str)

    for signal, definition in SIGNAL_DEFINITIONS.items():
        mask = df["signal"].eq(signal)

        if not mask.any():
            raise ValueError(f"Missing signal: {signal}")

        if not df.loc[mask, "diagnostic_id"].eq(
            definition.diagnostic_id
        ).all():
            raise ValueError(f"Unexpected diagnostic ID for {signal}")

        if not df.loc[mask, "unit"].eq(definition.raw_unit).all():
            raise ValueError(f"Unexpected raw unit for {signal}")

        df.loc[mask, "value_converted"] = (
            df.loc[mask, "value"] / definition.conversion_divisor
        )

        df.loc[mask, "unit_converted"] = definition.target_unit

    logger.info("Unit conversion completed for %d signals.", len(SIGNAL_DEFINITIONS))

    return df


def validate_odometer(df: pd.DataFrame) -> pd.DataFrame:
    """Check consistency between paired odometer signals."""
    keys = ["vehicle", "period", "datetime_utc"]

    odometer = df.loc[
        df["signal"].eq("odometer"),
        keys + ["value_converted"],
    ].rename(columns={"value_converted": "odometer_mi"})

    raw_odometer = df.loc[
        df["signal"].eq("raw_odometer"),
        keys + ["value_converted"],
    ].rename(columns={"value_converted": "raw_odometer_mi"})

    if odometer.empty or raw_odometer.empty:
        raise ValueError("Odometer measurements are missing.")

    # An outer join exposes missing observations in either signal.
    comparison = odometer.merge(
        raw_odometer,
        on=keys,
        how="outer",
        indicator=True,
        validate="one_to_one",
    )

    comparison["difference_mi"] = (
        comparison["odometer_mi"] - comparison["raw_odometer_mi"]
    ).abs()

    comparison["is_match"] = (
        comparison["_merge"].eq("both")
        & comparison["difference_mi"].le(ODOMETER_TOLERANCE_MI)
    )

    logger.info(
        "Odometer validation: %d matched, %d mismatched.",
        comparison["is_match"].sum(),
        (~comparison["is_match"]).sum(),
    )

    return comparison


def segment_periods(df: pd.DataFrame) -> pd.DataFrame:
    """Assign local dates and relative analysis weeks."""
    df = df.copy()

    df["local_date"] = df["datetime_local"].dt.date
    df["period_day"] = pd.Series(pd.NA, index=df.index, dtype="Int64")

    for period, (start, end) in ANALYSIS_PERIODS.items():
        mask = df["period"].eq(period)

        start_date = start.date()
        period_days = (end.date() - start_date).days

        # Calendar dates avoid daylight saving time offsets in day counts.
        days = df.loc[mask, "local_date"].map(
            lambda date: (date - start_date).days + 1
        )

        if not days.between(1, period_days).all():
            raise ValueError(f"Invalid analysis day for {period}")

        df.loc[mask, "period_day"] = days

    if df["period_day"].isna().any():
        raise ValueError("Unassigned analysis period days detected.")

    df["period_week"] = ((df["period_day"] - 1) // 7 + 1).astype(int)

    df["period_week_label"] = (
        df["period"] + "_week_" + df["period_week"].astype(str)
    )

    logger.info("Period segmentation completed.")

    return df


def save_processed_data(
    df: pd.DataFrame,
    odometer_comparison: pd.DataFrame,
) -> None:
    """Save processed telemetry and odometer validation results."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    telemetry_path = PROCESSED_DATA_DIR / "processed_telemetry.csv"
    validation_path = PROCESSED_DATA_DIR / "odometer_validation.csv"

    df.to_csv(telemetry_path, index=False)
    odometer_comparison.to_csv(validation_path, index=False)

    logger.info("Saved processed telemetry: %d records.", len(df))
    logger.info("Saved odometer validation: %d records.", len(odometer_comparison))


def main() -> None:
    """Run the complete telemetry preprocessing pipeline."""
    df = load_raw_data()
    raw_count = len(df)

    df = standardize_timestamps(df)
    df = clean_data(df)
    df = enforce_period_boundaries(df)
    df = convert_units(df)

    odometer_comparison = validate_odometer(df)

    if not odometer_comparison["is_match"].all():
        raise ValueError("Odometer validation failed.")

    df = segment_periods(df)

    save_processed_data(df, odometer_comparison)

    logger.info("Raw records: %d", raw_count)
    logger.info("Processed records: %d", len(df))
    logger.info("Removed records: %d", raw_count - len(df))
    logger.info("Final columns: %d", len(df.columns))
    logger.info("Data preprocessing completed successfully.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    main()