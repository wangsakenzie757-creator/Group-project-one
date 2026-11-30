-- Project OASIS: put the historical RIVM + KNMI data into the Reading table (ERD structure)
-- Run in MySQL Workbench AFTER import_history.py (needs the raw_ tables).
-- Safe to run again: it deletes and re-inserts only the RIVM station readings.
--
-- How it fits the ERD:
--   * Each official Luchtmeetnet station in Eindhoven becomes a Device
--     (NL10236 = Genovevalaan, NL10237 = Noordbrabantlaan), in its own Area in Eindhoven.
--   * One Reading per station per hour: PM10 + PM2.5 from RIVM, temperature/humidity/pressure from KNMI.
--   * pm_1 stays empty: RIVM does not publish PM1.
--   * measured_at = END of the measured hour in UTC (RIVM times are UTC+01:00, so minus 1 hour).
--     KNMI timestamps also mark the end of the hour, so both line up.
--   * Values are rounded to whole numbers because the ERD uses INT for all measurements.

USE oasis;

-- 1. Make sure the parent rows exist (Role -> User, City -> Area -> Device)
INSERT INTO `Role` (`name`)
SELECT 'admin' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `Role` WHERE `name` = 'admin');
SET @role_id = (SELECT `role_id` FROM `Role` WHERE `name` = 'admin' LIMIT 1);

INSERT INTO `City` (`name`)
SELECT 'Eindhoven' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `City` WHERE `name` = 'Eindhoven');
SET @city_id = (SELECT `city_id` FROM `City` WHERE `name` = 'Eindhoven' LIMIT 1);

INSERT INTO `Area` (`city_id`, `name`)
SELECT @city_id, 'Genovevalaan' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `Area` WHERE `city_id` = @city_id AND `name` = 'Genovevalaan');
INSERT INTO `Area` (`city_id`, `name`)
SELECT @city_id, 'Noordbrabantlaan' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `Area` WHERE `city_id` = @city_id AND `name` = 'Noordbrabantlaan');
SET @area_gen = (SELECT `area_id` FROM `Area` WHERE `city_id` = @city_id AND `name` = 'Genovevalaan' LIMIT 1);
SET @area_nbl = (SELECT `area_id` FROM `Area` WHERE `city_id` = @city_id AND `name` = 'Noordbrabantlaan' LIMIT 1);

INSERT INTO `User` (`role_id`, `username`, `email`, `password_hash`)
SELECT @role_id, 'data_import', 'data_import@oasis.local', 'NO_LOGIN' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `User` WHERE `username` = 'data_import');
SET @user_id = (SELECT `user_id` FROM `User` WHERE `username` = 'data_import' LIMIT 1);

INSERT INTO `Device` (`area_id`, `user_id`, `hardware`, `installed_at`)
SELECT @area_gen, @user_id, 'RIVM station NL10236', '2023-01-01 00:00:00' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `Device` WHERE `hardware` = 'RIVM station NL10236');
INSERT INTO `Device` (`area_id`, `user_id`, `hardware`, `installed_at`)
SELECT @area_nbl, @user_id, 'RIVM station NL10237', '2023-01-01 00:00:00' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `Device` WHERE `hardware` = 'RIVM station NL10237');

-- 2. Remove earlier imported station readings, so running this again gives no duplicates
DELETE r FROM `Reading` r
JOIN `Device` d ON d.`device_id` = r.`device_id`
WHERE d.`hardware` LIKE 'RIVM station %';

-- 3. Insert one row per station per hour: PM10 + PM2.5 side by side, plus KNMI weather
INSERT INTO `Reading`
  (`device_id`, `pm_1`, `pm_2_5`, `pm_10`, `temperature`, `humidity`, `pressure`, `measured_at`)
SELECT
  d.`device_id`,
  NULL                         AS pm_1,
  ROUND(pm.pm_2_5)             AS pm_2_5,
  ROUND(pm.pm_10)              AS pm_10,
  ROUND(w.temperature_c)       AS temperature,
  w.humidity                   AS humidity,
  ROUND(w.pressure_hpa)        AS pressure,
  pm.hour_end_utc              AS measured_at
FROM (
  SELECT station,
         hour_end_utc,
         MAX(CASE WHEN component = 'PM2.5' THEN value END) AS pm_2_5,
         MAX(CASE WHEN component = 'PM10'  THEN value END) AS pm_10
  FROM (
    SELECT measurement_location_id AS station, component,
           end_date_time_utc_01_00 - INTERVAL 1 HOUR AS hour_end_utc, value
    FROM (
      SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2023_pm10_english
      UNION ALL SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2023_pm25_english
      UNION ALL SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2024_pm10_english
      UNION ALL SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2024_pm25_english
      UNION ALL SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2025_pm10_english
      UNION ALL SELECT measurement_location_id, component, measurement_duration, end_date_time_utc_01_00, value FROM raw_2025_pm25_english
    ) AS all_pm
    WHERE measurement_location_id IN ('NL10236', 'NL10237')
      AND measurement_duration = 'hour'
      AND value IS NOT NULL
      AND value >= 0
  ) AS eindhoven_pm
  GROUP BY station, hour_end_utc
) AS pm
JOIN `Device` d
  ON d.`hardware` = CONCAT('RIVM station ', pm.station)
LEFT JOIN raw_knmi_eindhoven_hourly_2016_2026 w
  ON w.timestamp_utc = pm.hour_end_utc;

-- 4. Check the result
SELECT d.`hardware`, a.`name` AS area, COUNT(*) AS readings,
       MIN(r.`measured_at`) AS first_hour, MAX(r.`measured_at`) AS last_hour,
       SUM(r.`pm_2_5` IS NOT NULL) AS with_pm_2_5,
       SUM(r.`pm_10` IS NOT NULL)  AS with_pm_10,
       SUM(r.`temperature` IS NOT NULL) AS with_weather
FROM `Reading` r
JOIN `Device` d ON d.`device_id` = r.`device_id`
JOIN `Area` a   ON a.`area_id` = d.`area_id`
WHERE d.`hardware` LIKE 'RIVM station %'
GROUP BY d.`hardware`, a.`name`;

SELECT * FROM `Reading` r
JOIN `Device` d ON d.`device_id` = r.`device_id`
WHERE d.`hardware` LIKE 'RIVM station %'
ORDER BY r.`measured_at`
LIMIT 20;