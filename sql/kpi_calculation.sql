-- Total observed distance by vehicle and period

SELECT
    vehicle,
    period,
    COUNT(*) AS record_count,
    COUNT(DISTINCT local_date) AS observed_days,
    ROUND(ARG_MIN(value_converted, datetime_utc), 2)
        AS starting_odometer_mi,
    ROUND(ARG_MAX(value_converted, datetime_utc), 2)
        AS ending_odometer_mi,
    ROUND(
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc), 2
    ) AS total_distance_mi,
    ROUND(
        (
            ARG_MAX(value_converted, datetime_utc)
            - ARG_MIN(value_converted, datetime_utc)
        ) / NULLIF(COUNT(DISTINCT local_date), 0), 2
    ) AS avg_observed_daily_distance_mi
FROM telemetry
WHERE signal = 'odometer'
GROUP BY vehicle, period
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END;


-- Total engine operating hours by vehicle and period

SELECT
    vehicle,
    period,
    COUNT(*) AS record_count,
    COUNT(DISTINCT local_date) AS observed_days,
    ROUND(ARG_MIN(value_converted, datetime_utc), 2)
        AS starting_engine_hours,
    ROUND(ARG_MAX(value_converted, datetime_utc), 2)
        AS ending_engine_hours,
    ROUND(
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc), 2
    ) AS total_engine_hours,
    ROUND(
        (
            ARG_MAX(value_converted, datetime_utc)
            - ARG_MIN(value_converted, datetime_utc)
        ) / NULLIF(COUNT(DISTINCT local_date), 0), 2
    ) AS avg_observed_daily_engine_hours
FROM telemetry
WHERE signal = 'engine_hours'
GROUP BY vehicle, period
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END;


-- Soot load metrics by vehicle and period

SELECT
    vehicle,
    period,
    COUNT(*) AS soot_record_count,
    ROUND(ARG_MIN(value_converted, datetime_utc), 2)
        AS starting_soot_pct,
    ROUND(ARG_MAX(value_converted, datetime_utc), 2)
        AS ending_soot_pct,
    ROUND(
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc), 2
    ) AS net_soot_change_pp,
    ROUND(AVG(value_converted), 2) AS mean_soot_pct,
    ROUND(MEDIAN(value_converted), 2) AS median_soot_pct,
    ROUND(STDDEV_SAMP(value_converted), 2) AS std_soot_pp,
    ROUND(MIN(value_converted), 2) AS min_soot_pct,
    ROUND(MAX(value_converted), 2) AS max_soot_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE value_converted > 100
        ) / NULLIF(COUNT(*), 0), 2
    ) AS above_100_record_pct
FROM telemetry
WHERE signal = 'soot_load'
GROUP BY vehicle, period
ORDER BY
    vehicle,
    CASE WHEN period = 'before' THEN 1 ELSE 2 END;


-- Consolidated vehicle-level KPI summary

WITH distance_metrics AS (
    SELECT
        vehicle,
        period,
        COUNT(DISTINCT local_date) AS distance_observed_days,
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc)
            AS total_distance_mi
    FROM telemetry
    WHERE signal = 'odometer'
    GROUP BY vehicle, period
),

engine_metrics AS (
    SELECT
        vehicle,
        period,
        COUNT(DISTINCT local_date) AS engine_observed_days,
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc)
            AS total_engine_hours
    FROM telemetry
    WHERE signal = 'engine_hours'
    GROUP BY vehicle, period
),

soot_metrics AS (
    SELECT
        vehicle,
        period,
        COUNT(*) AS soot_record_count,
        ARG_MIN(value_converted, datetime_utc)
            AS starting_soot_pct,
        ARG_MAX(value_converted, datetime_utc)
            AS ending_soot_pct,
        ARG_MAX(value_converted, datetime_utc)
        - ARG_MIN(value_converted, datetime_utc)
            AS net_soot_change_pp,
        AVG(value_converted) AS mean_soot_pct,
        MEDIAN(value_converted) AS median_soot_pct,
        STDDEV_SAMP(value_converted) AS std_soot_pp,
        MIN(value_converted) AS min_soot_pct,
        MAX(value_converted) AS max_soot_pct,
        100.0 * COUNT(*) FILTER (
            WHERE value_converted > 100
        ) / NULLIF(COUNT(*), 0) AS above_100_record_pct
    FROM telemetry
    WHERE signal = 'soot_load'
    GROUP BY vehicle, period
),

vehicle_periods AS (
    SELECT DISTINCT vehicle, period
    FROM telemetry
)

SELECT
    v.vehicle,
    v.period,
    d.distance_observed_days,
    e.engine_observed_days,
    ROUND(d.total_distance_mi, 2) AS total_distance_mi,
    ROUND(e.total_engine_hours, 2) AS total_engine_hours,
    ROUND(
        d.total_distance_mi
        / NULLIF(d.distance_observed_days, 0), 2
    ) AS avg_observed_daily_distance_mi,
    ROUND(
        e.total_engine_hours
        / NULLIF(e.engine_observed_days, 0), 2
    ) AS avg_observed_daily_engine_hours,
    ROUND(
        d.total_distance_mi
        / NULLIF(e.total_engine_hours, 0), 2
    ) AS miles_per_engine_hour,
    s.soot_record_count,
    ROUND(s.starting_soot_pct, 2) AS starting_soot_pct,
    ROUND(s.ending_soot_pct, 2) AS ending_soot_pct,
    ROUND(s.net_soot_change_pp, 2) AS net_soot_change_pp,
    ROUND(s.mean_soot_pct, 2) AS mean_soot_pct,
    ROUND(s.median_soot_pct, 2) AS median_soot_pct,
    ROUND(s.std_soot_pp, 2) AS std_soot_pp,
    ROUND(s.min_soot_pct, 2) AS min_soot_pct,
    ROUND(s.max_soot_pct, 2) AS max_soot_pct,
    ROUND(s.above_100_record_pct, 2) AS above_100_record_pct
FROM vehicle_periods AS v
LEFT JOIN distance_metrics AS d
    ON v.vehicle = d.vehicle
    AND v.period = d.period
LEFT JOIN engine_metrics AS e
    ON v.vehicle = e.vehicle
    AND v.period = e.period
LEFT JOIN soot_metrics AS s
    ON v.vehicle = s.vehicle
    AND v.period = s.period
ORDER BY
    v.vehicle,
    CASE WHEN v.period = 'before' THEN 1 ELSE 2 END;


-- Before-and-after comparison of observed soot load

WITH period_metrics AS (
    SELECT
        vehicle,
        period,
        AVG(value_converted) AS mean_soot_pct,
        MEDIAN(value_converted) AS median_soot_pct,
        100.0 * COUNT(*) FILTER (
            WHERE value_converted > 100
        ) / NULLIF(COUNT(*), 0) AS above_100_record_pct
    FROM telemetry
    WHERE signal = 'soot_load'
    GROUP BY vehicle, period
)

SELECT
    b.vehicle,
    ROUND(b.mean_soot_pct, 2) AS before_mean_soot_pct,
    ROUND(a.mean_soot_pct, 2) AS after_mean_soot_pct,
    ROUND(
        a.mean_soot_pct - b.mean_soot_pct, 2
    ) AS mean_soot_change_pp,
    ROUND(
        100.0 * (a.mean_soot_pct - b.mean_soot_pct)
        / NULLIF(b.mean_soot_pct, 0), 2
    ) AS mean_soot_change_pct,
    ROUND(b.median_soot_pct, 2) AS before_median_soot_pct,
    ROUND(a.median_soot_pct, 2) AS after_median_soot_pct,
    ROUND(
        a.median_soot_pct - b.median_soot_pct, 2
    ) AS median_soot_change_pp,
    ROUND(
        b.above_100_record_pct, 2
    ) AS before_above_100_record_pct,
    ROUND(
        a.above_100_record_pct, 2
    ) AS after_above_100_record_pct,
    ROUND(
        a.above_100_record_pct - b.above_100_record_pct, 2
    ) AS above_100_record_change_pp
FROM period_metrics AS b
LEFT JOIN period_metrics AS a
    ON b.vehicle = a.vehicle
    AND a.period = 'after'
WHERE b.period = 'before'
ORDER BY b.vehicle;