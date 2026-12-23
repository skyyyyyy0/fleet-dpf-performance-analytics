"""Signal definitions and unit conversion rules for fleet telemetry."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SignalDefinition:
    """Metadata and conversion rules for a telemetry signal."""

    diagnostic_id: str
    diagnostic_name: str
    raw_unit: str
    conversion_divisor: float
    target_unit: str


SIGNAL_DEFINITIONS: dict[str, SignalDefinition] = {
    "soot_load": SignalDefinition(
        diagnostic_id="SYN_001",
        diagnostic_name="DPF soot load",
        raw_unit="UnitOfMeasurePercentageId",
        conversion_divisor=1.0,
        target_unit="%",
    ),
    "active_regeneration": SignalDefinition(
        diagnostic_id="SYN_002",
        diagnostic_name="DPF active regeneration status",
        raw_unit="UnitOfMeasureNoneId",
        conversion_divisor=1.0,
        target_unit="unitless",
    ),
    "odometer": SignalDefinition(
        diagnostic_id="SYN_003",
        diagnostic_name="Odometer",
        raw_unit="UnitOfMeasureMetersId",
        conversion_divisor=1609.344,
        target_unit="mi",
    ),
    "raw_odometer": SignalDefinition(
        diagnostic_id="SYN_004",
        diagnostic_name="Raw odometer",
        raw_unit="UnitOfMeasureMetersId",
        conversion_divisor=1609.344,
        target_unit="mi",
    ),
    "engine_hours": SignalDefinition(
        diagnostic_id="SYN_005",
        diagnostic_name="Total engine operating time",
        raw_unit="UnitOfMeasureSecondsId",
        conversion_divisor=3600.0,
        target_unit="h",
    ),
}


RAW_TELEMETRY_COLUMNS = (
    "vehicle",
    "period",
    "signal",
    "diagnostic_id",
    "datetime_raw",
    "value",
    "unit",
)