"""Export reproducible synthetic telemetry and reference datasets."""

import logging

import pandas as pd

from config.settings import (
    RAW_DATA_DIR,
    VEHICLE_MAPPING_PATH,
    DIAGNOSTIC_MAPPING_PATH,
    RANDOM_SEED,
)
from config.fleet import FLEET_PROFILES
from config.signals import SIGNAL_DEFINITIONS

from src.generate_synthetic_data import (
    generate_fleet_telemetry,
    simulate_soot_behavior,
)
from src.inject_data_quality_issues import (
    generate_raw_telemetry,
)

logger = logging.getLogger(__name__)


def export_vehicle_mapping() -> None:
    """Export synthetic vehicle reference information."""

    records = [
        {
            "vehicle": vehicle,
            "operating_profile": profile.operating_profile,
        }
        for vehicle, profile in FLEET_PROFILES.items()
    ]

    mapping = pd.DataFrame(records)

    VEHICLE_MAPPING_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    mapping.to_csv(
        VEHICLE_MAPPING_PATH,
        index=False,
    )

    logger.info(
        "Vehicle mapping exported: %s records",
        len(mapping),
    )


def export_diagnostic_mapping() -> None:
    """Export signal identifiers and measurement metadata."""

    records = [
        {
            "signal": signal,
            "diagnostic_id": definition.diagnostic_id,
            "diagnostic_name": definition.diagnostic_name,
            "raw_unit": definition.raw_unit,
            "conversion_divisor": definition.conversion_divisor,
            "target_unit": definition.target_unit,
        }
        for signal, definition in SIGNAL_DEFINITIONS.items()
    ]

    mapping = pd.DataFrame(records)

    DIAGNOSTIC_MAPPING_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    mapping.to_csv(
        DIAGNOSTIC_MAPPING_PATH,
        index=False,
    )

    logger.info(
        "Diagnostic mapping exported: %s records",
        len(mapping),
    )


def export_raw_telemetry(
    seed: int = RANDOM_SEED,
) -> None:
    """Generate and export synthetic raw telemetry."""

    telemetry = generate_fleet_telemetry(seed=seed)

    telemetry = simulate_soot_behavior(
        telemetry,
        seed=seed,
    )

    raw = generate_raw_telemetry(
        telemetry,
        seed=seed,
    )

    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        RAW_DATA_DIR / "raw_telemetry_synthetic.csv"
    )

    raw.to_csv(output_path, index=False)

    logger.info(
        "Raw telemetry exported: %s rows, %s columns",
        *raw.shape,
    )

    logger.info(
        "Duplicate records: %s",
        raw.duplicated().sum(),
    )

    logger.info("Output path: %s", output_path)


def main() -> None:
    """Export all synthetic datasets."""

    export_vehicle_mapping()
    export_diagnostic_mapping()
    export_raw_telemetry()

    logger.info("Synthetic data export completed.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(message)s",
    )

    main()