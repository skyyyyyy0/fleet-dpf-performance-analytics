"""Execute SQL analyses and export results for reporting."""

import logging
from pathlib import Path

import duckdb

from config.settings import PROJECT_ROOT, PROCESSED_DATA_DIR, TABLE_DIR

logger = logging.getLogger(__name__)

SQL_DIR = PROJECT_ROOT / "sql"

ANALYSIS_QUERIES = {
    "exploratory_analysis.sql": (
        "signal_coverage",
        "soot_descriptive_statistics",
        "soot_distribution",
        "weekly_soot_summary",
        "sampling_intervals",
    ),
    "kpi_calculation.sql": (
        "distance_metrics",
        "engine_hours_metrics",
        "soot_metrics",
        "vehicle_kpi_summary",
        "before_after_comparison",
    ),
}


def register_telemetry(
    connection: duckdb.DuckDBPyConnection,
    file_path: Path,
) -> None:
    """Register processed telemetry as a DuckDB view."""

    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    connection.read_csv(
        str(file_path),
        dtype={
            "datetime_utc": "TIMESTAMPTZ",
            "local_date": "DATE",
        },
    ).create_view("telemetry")

    record_count = connection.execute(
        "SELECT COUNT(*) FROM telemetry"
    ).fetchone()[0]

    if record_count == 0:
        raise ValueError("Processed telemetry is empty.")

    logger.info("Registered telemetry: %s records.", f"{record_count:,}")


def execute_sql_file(
    connection: duckdb.DuckDBPyConnection,
    sql_path: Path,
    output_names: tuple[str, ...],
    output_dir: Path,
) -> None:
    """Execute SQL queries and export their results."""

    statements = connection.extract_statements(
        sql_path.read_text(encoding="utf-8")
    )

    # Prevent results from being assigned to incorrect output files.
    if len(statements) != len(output_names):
        raise ValueError(
            f"{sql_path.name}: expected {len(output_names)} queries, "
            f"found {len(statements)}."
        )

    logger.info("Executing %s.", sql_path.name)

    for statement, output_name in zip(statements, output_names):
        result = connection.execute(statement.query).df()

        output_path = output_dir / f"{output_name}.csv"
        result.to_csv(output_path, index=False)

        logger.info(
            "Saved %s: %d rows, %d columns.",
            output_path.name,
            len(result),
            len(result.columns),
        )


def main() -> None:
    """Run exploratory and KPI analyses."""

    data_path = PROCESSED_DATA_DIR / "processed_telemetry.csv"
    output_dir = TABLE_DIR / "sql_analysis"
    output_dir.mkdir(parents=True, exist_ok=True)

    with duckdb.connect() as connection:
        register_telemetry(connection, data_path)

        for sql_file, output_names in ANALYSIS_QUERIES.items():
            execute_sql_file(
                connection,
                SQL_DIR / sql_file,
                output_names,
                output_dir,
            )

    logger.info("SQL analysis completed successfully.")
    logger.info("Results saved to %s.", output_dir)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )
    main()