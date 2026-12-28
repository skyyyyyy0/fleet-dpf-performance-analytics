-- Signal coverage by vehicle and analysis period

SELECT
    vehicle,
    period,
    signal,
    COUNT(*) AS record_count,
    COUNT(DISTINCT local_date) AS observed_days,
    ROUND(
        COUNT(*) * 1.0
        / NULLIF(COUNT(DISTINCT local_date), 0),
        2
    ) AS avg_daily_records
FROM telemetry
GROUP BY
    vehicle,
    period,
    signal
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END,
    signal;


-- Descriptive statistics for soot load

SELECT
    vehicle,
    period,
    COUNT(*) AS record_count,
    ROUND(AVG(value_converted), 2) AS mean_soot_pct,
    ROUND(MEDIAN(value_converted), 2) AS median_soot_pct,
    ROUND(STDDEV_SAMP(value_converted), 2) AS std_soot_pp,
    ROUND(MIN(value_converted), 2) AS min_soot_pct,
    ROUND(MAX(value_converted), 2) AS max_soot_pct,
    ROUND(
        QUANTILE_CONT(value_converted, 0.25), 2
    ) AS q1_soot_pct,
    ROUND(
        QUANTILE_CONT(value_converted, 0.75), 2
    ) AS q3_soot_pct
FROM telemetry
WHERE signal = 'soot_load'
GROUP BY
    vehicle,
    period
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END;


-- Distribution of observed soot load values

SELECT
    vehicle,
    period,
    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE value_converted = 0
    ) AS zero_records,

    COUNT(*) FILTER (
        WHERE value_converted > 0
          AND value_converted < 80
    ) AS below_80,

    COUNT(*) FILTER (
        WHERE value_converted BETWEEN 80 AND 100
    ) AS between_80_and_100,

    COUNT(*) FILTER (
        WHERE value_converted > 100
          AND value_converted < 120
    ) AS above_100_below_120,

    COUNT(*) FILTER (
        WHERE value_converted >= 120
    ) AS at_or_above_120,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE value_converted > 100
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS above_100_record_pct

FROM telemetry
WHERE signal = 'soot_load'
GROUP BY
    vehicle,
    period
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END;


-- Weekly soot load trends

SELECT
    vehicle,
    period,
    period_week,
    COUNT(*) AS record_count,
    COUNT(DISTINCT local_date) AS observed_days,
    ROUND(AVG(value_converted), 2) AS mean_soot_pct,
    ROUND(MEDIAN(value_converted), 2) AS median_soot_pct,
    ROUND(STDDEV_SAMP(value_converted), 2) AS std_soot_pp,
    ROUND(MIN(value_converted), 2) AS min_soot_pct,
    ROUND(MAX(value_converted), 2) AS max_soot_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE value_converted > 100
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS above_100_record_pct
FROM telemetry
WHERE signal = 'soot_load'
GROUP BY
    vehicle,
    period,
    period_week
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END,
    period_week;


-- Within-day sampling intervals
-- Exclude overnight and weekend gaps from sampling statistics.

WITH previous_observation AS (
    SELECT
        vehicle,
        period,
        signal,
        datetime_utc,
        LAG(datetime_utc) OVER (
            PARTITION BY vehicle, period, signal, local_date
            ORDER BY datetime_utc
        ) AS previous_datetime
    FROM telemetry
),

sampling_intervals AS (
    SELECT
        vehicle,
        period,
        signal,
        EPOCH(
            datetime_utc - previous_datetime
        ) / 60.0 AS interval_minutes
    FROM previous_observation
    WHERE previous_datetime IS NOT NULL
)

SELECT
    vehicle,
    period,
    signal,
    COUNT(*) AS interval_count,
    ROUND(MIN(interval_minutes), 4) AS min_interval_min,
    ROUND(AVG(interval_minutes), 4) AS mean_interval_min,
    ROUND(MEDIAN(interval_minutes), 4) AS median_interval_min,
    ROUND(
        QUANTILE_CONT(interval_minutes, 0.90), 4
    ) AS p90_interval_min,
    ROUND(
        QUANTILE_CONT(interval_minutes, 0.95), 4
    ) AS p95_interval_min,
    ROUND(MAX(interval_minutes), 4) AS max_interval_min,
    COUNT(*) FILTER (
        WHERE interval_minutes <= 0
    ) AS nonpositive_intervals
FROM sampling_intervals
GROUP BY
    vehicle,
    period,
    signal
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END,
    signal;