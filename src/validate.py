"""Validate processed telemetry before downstream analysis."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from config.settings import (
    ANALYSIS_PERIODS,
    LOCAL_TZ,
    PROCESSED_DATA_DIR,
    TABLE_DIR,
    TARGET_VEHICLES,
)
from config.signals import RAW_TELEMETRY_COLUMNS, SIGNAL_DEFINITIONS
from config.simulation import MIN_SOOT_PCT, MAX_SOOT_PCT

logger = logging.getLogger(__name__)

PROCESSED_COLUMNS = (
    *RAW_TELEMETRY_COLUMNS,
    "datetime_utc",
    "datetime_local",
    "value_converted",
    "unit_converted",
    "local_date",
    "period_day",
    "period_week",
    "period_week_label",
)

COUNTER_SIGNALS = (
    "odometer",
    "raw_odometer",
    "engine_hours",
)


def load_processed_data(file_path: Path | None = None) -> pd.DataFrame:
    """Load processed telemetry and restore analysis data types."""
    if file_path is None:
        file_path = PROCESSED_DATA_DIR / "processed_telemetry.csv"

    df = pd.read_csv(file_path)

    missing_columns = set(PROCESSED_COLUMNS) - set(df.columns)

    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")

    if df.empty:
        raise ValueError("Processed dataset is empty.")

    df["datetime_utc"] = pd.to_datetime(
        df["datetime_utc"], format="mixed", utc=True, errors="raise"
    )

    df["datetime_local"] = pd.to_datetime(
        df["datetime_local"], format="mixed", utc=True, errors="raise"
    ).dt.tz_convert(LOCAL_TZ)

    df["local_date"] = pd.to_datetime(
        df["local_date"], errors="raise"
    ).dt.date

    for column in ("value", "value_converted", "period_day", "period_week"):
        df[column] = pd.to_numeric(df[column], errors="raise")

    logger.info("Loaded processed telemetry: %d rows, %d columns.", *df.shape)

    return df


def check_data_integrity(df: pd.DataFrame) -> pd.DataFrame:
    """Validate structural, temporal, and measurement integrity."""
    observation_keys = ["vehicle", "signal", "datetime_utc"]

    raw_timestamps = pd.to_datetime(
        df["datetime_raw"], format="mixed", utc=True, errors="coerce"
    )

    checks = {
        "missing_values": int(df.isna().sum().sum()),
        "unexpected_columns": len(set(df.columns) - set(PROCESSED_COLUMNS)),
        "duplicate_observations": int(df.duplicated(observation_keys).sum()),
        "unknown_vehicles": int((~df["vehicle"].isin(TARGET_VEHICLES)).sum()),
        "unknown_signals": int((~df["signal"].isin(SIGNAL_DEFINITIONS)).sum()),
        "invalid_periods": int((~df["period"].isin(ANALYSIS_PERIODS)).sum()),
        "raw_timestamp_mismatches": int(
            raw_timestamps.ne(df["datetime_utc"]).sum()
        ),
        "timestamp_mismatches": int(
            df["datetime_utc"].ne(df["datetime_local"]).sum()
        ),
        "local_date_mismatches": int(
            df["local_date"].ne(df["datetime_local"].dt.date).sum()
        ),
        "week_assignment_mismatches": int(
            df["period_week"].ne((df["period_day"] - 1) // 7 + 1).sum()
        ),
        "week_label_mismatches": int(
            df["period_week_label"].ne(
                df["period"] + "_week_" + df["period_week"].astype(str)
            ).sum()
        ),
    }

    invalid_boundaries = 0
    invalid_period_days = 0

    for period, (start, end) in ANALYSIS_PERIODS.items():
        group = df.loc[df["period"].eq(period)]

        invalid_boundaries += int(
            (~group["datetime_local"].ge(start)
             | ~group["datetime_local"].lt(end)).sum()
        )

        expected_days = group["local_date"].map(
            lambda date: (date - start.date()).days + 1
        )

        period_days = (end.date() - start.date()).days

        invalid_period_days += int(
            (
                group["period_day"].ne(expected_days)
                | ~group["period_day"].between(1, period_days)
            ).sum()
        )

    checks["invalid_period_boundaries"] = invalid_boundaries
    checks["invalid_period_days"] = invalid_period_days

    invalid_metadata = 0
    invalid_conversions = 0

    for signal, definition in SIGNAL_DEFINITIONS.items():
        group = df.loc[df["signal"].eq(signal)]

        invalid_metadata += int(
            (
                group["diagnostic_id"].ne(definition.diagnostic_id)
                | group["unit"].ne(definition.raw_unit)
                | group["unit_converted"].ne(definition.target_unit)
            ).sum()
        )

        expected_values = group["value"] / definition.conversion_divisor

        # Allow small floating-point differences after CSV serialization.
        invalid_conversions += int(
            (~np.isclose(
                group["value_converted"],
                expected_values,
                rtol=1e-9,
                atol=1e-9,
            )).sum()
        )

    checks["invalid_signal_metadata"] = invalid_metadata
    checks["invalid_unit_conversions"] = invalid_conversions

    return pd.DataFrame([
        {
            "check": name,
            "issue_count": count,
            "status": "PASS" if count == 0 else "FAIL",
        }
        for name, count in checks.items()
    ])


def check_data_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """Evaluate coverage against the expected operating calendar."""
    keys = ["vehicle", "period", "signal"]

    expected_index = pd.MultiIndex.from_product(
        [
            TARGET_VEHICLES,
            ANALYSIS_PERIODS,
            SIGNAL_DEFINITIONS,
        ],
        names=keys,
    )

    coverage = (
        df.groupby(keys)
        .agg(
            record_count=("value", "size"),
            observed_days=("local_date", "nunique"),
            observed_weeks=("period_week", "nunique"),
        )
        .reindex(expected_index, fill_value=0)
        .reset_index()
    )

    for period, (start, end) in ANALYSIS_PERIODS.items():
        mask = coverage["period"].eq(period)

        calendar_days = (end.date() - start.date()).days

        # The synthetic fleet follows a weekday operating schedule.
        operating_dates = pd.bdate_range(
            start=start.date(),
            end=end.date(),
            inclusive="left",
        )

        expected_weeks = {
            (date.date() - start.date()).days // 7 + 1
            for date in operating_dates
        }

        coverage.loc[mask, "calendar_days"] = calendar_days
        coverage.loc[mask, "expected_days"] = len(operating_dates)
        coverage.loc[mask, "expected_weeks"] = len(expected_weeks)

    count_columns = ["calendar_days", "expected_days", "expected_weeks"]
    coverage[count_columns] = coverage[count_columns].astype(int)

    coverage["daily_coverage_pct"] = (
        coverage["observed_days"] / coverage["expected_days"] * 100
    ).round(2)

    coverage["weekly_coverage_pct"] = (
        coverage["observed_weeks"] / coverage["expected_weeks"] * 100
    ).round(2)

    coverage["status"] = "PASS"

    incomplete_coverage = (
        coverage["observed_days"].ne(coverage["expected_days"])
        | coverage["observed_weeks"].ne(coverage["expected_weeks"])
    )

    coverage.loc[incomplete_coverage, "status"] = "WARNING"
    coverage.loc[coverage["record_count"].eq(0), "status"] = "FAIL"

    return coverage


def check_signal_values(df: pd.DataFrame) -> pd.DataFrame:
    """Validate measurement ranges and regeneration status values."""
    records = []

    for signal, group in df.groupby("signal"):
        values = group["value_converted"]

        invalid_numeric = int((~np.isfinite(values)).sum())
        negative_values = int(values.lt(0).sum())

        invalid_status = 0
        invalid_range = 0
        above_100 = 0

        if signal == "active_regeneration":
            invalid_status = int((~values.isin([0, 1])).sum())

        elif signal == "soot_load":
            invalid_range = int(
                (~values.between(MIN_SOOT_PCT, MAX_SOOT_PCT)).sum()
            )

            # Values above 100% are valid within the simulation model.
            above_100 = int(values.gt(100).sum())

        failed = any([
            invalid_numeric,
            negative_values,
            invalid_status,
            invalid_range,
        ])

        records.append({
            "signal": signal,
            "record_count": len(group),
            "min_value": values.min(),
            "max_value": values.max(),
            "invalid_numeric": invalid_numeric,
            "negative_values": negative_values,
            "invalid_status": invalid_status,
            "invalid_range": invalid_range,
            "above_100_pct": above_100,
            "status": "FAIL" if failed else "PASS",
        })

    return pd.DataFrame(records)


def check_cumulative_counters(df: pd.DataFrame) -> pd.DataFrame:
    """Detect unexpected decreases in cumulative measurements."""
    counters = df.loc[df["signal"].isin(COUNTER_SIGNALS)].copy()

    counters = counters.sort_values(
        ["vehicle", "signal", "datetime_utc"]
    )

    # Check continuity across the before-and-after boundary.
    counters["delta"] = (
        counters.groupby(["vehicle", "signal"])["value_converted"].diff()
    )

    records = []

    for (vehicle, period, signal), group in counters.groupby(
        ["vehicle", "period", "signal"]
    ):
        negative_deltas = int(group["delta"].lt(0).sum())

        records.append({
            "vehicle": vehicle,
            "period": period,
            "signal": signal,
            "record_count": len(group),
            "negative_deltas": negative_deltas,
            "zero_deltas": int(group["delta"].eq(0).sum()),
            "positive_deltas": int(group["delta"].gt(0).sum()),
            "min_delta": group["delta"].min(),
            "max_delta": group["delta"].max(),
            "status": "FAIL" if negative_deltas else "PASS",
        })

    return pd.DataFrame(records)


def check_sampling_quality(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize within-day sampling intervals by signal."""
    keys = ["vehicle", "period", "signal"]

    data = df.sort_values(keys + ["datetime_utc"]).copy()

    # Exclude overnight and weekend gaps from sampling statistics.
    data["gap_min"] = (
        data.groupby(keys + ["local_date"])["datetime_utc"]
        .diff()
        .dt.total_seconds()
        .div(60)
    )

    summary = (
        data.groupby(keys)
        .agg(
            record_count=("value", "size"),
            interval_count=("gap_min", "count"),
            min_gap_min=("gap_min", "min"),
            median_gap_min=("gap_min", "median"),
            p90_gap_min=("gap_min", lambda values: values.quantile(0.90)),
            max_gap_min=("gap_min", "max"),
        )
        .reset_index()
    )

    gap_columns = [
        "min_gap_min",
        "median_gap_min",
        "p90_gap_min",
        "max_gap_min",
    ]

    summary[gap_columns] = summary[gap_columns].round(4)

    return summary


def save_quality_reports(
    reports: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Export detailed quality reports and validation results."""
    report_dir = TABLE_DIR / "data_quality"
    report_dir.mkdir(parents=True, exist_ok=True)

    summary_records = []

    for name, report in reports.items():
        report.to_csv(report_dir / f"{name}.csv", index=False)

        # Descriptive reports are not counted as pass/fail checks.
        if "status" not in report.columns:
            continue

        summary_records.append({
            "category": name,
            "total_checks": len(report),
            "passed": int(report["status"].eq("PASS").sum()),
            "warnings": int(report["status"].eq("WARNING").sum()),
            "failed": int(report["status"].eq("FAIL").sum()),
        })

    summary = pd.DataFrame(summary_records)
    summary.to_csv(report_dir / "quality_summary.csv", index=False)

    logger.info("Quality reports saved to %s", report_dir)

    return summary


def main() -> None:
    """Run data quality validation before downstream analysis."""
    df = load_processed_data()

    reports = {
        "data_integrity": check_data_integrity(df),
        "data_coverage": check_data_coverage(df),
        "signal_validation": check_signal_values(df),
        "counter_validation": check_cumulative_counters(df),
        "sampling_quality": check_sampling_quality(df),
    }

    summary = save_quality_reports(reports)

    total_checks = summary["total_checks"].sum()
    passed = summary["passed"].sum()
    warnings = summary["warnings"].sum()
    failed = summary["failed"].sum()

    logger.info("Total checks: %d", total_checks)
    logger.info("Passed: %d", passed)
    logger.info("Warnings: %d", warnings)
    logger.info("Failed: %d", failed)

    if failed:
        raise ValueError("Data quality validation failed.")

    if warnings:
        logger.warning("Data quality validation completed with warnings.")
    else:
        logger.info("All data quality checks passed.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    main()