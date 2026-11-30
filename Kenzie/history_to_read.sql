
USE oasis;
SET SQL_SAFE_UPDATES = 0;


DROP TEMPORARY TABLE IF EXISTS station_map;
CREATE TEMPORARY TABLE station_map (
  station_id VARCHAR(20) PRIMARY KEY,
  city       VARCHAR(50),
  area       VARCHAR(100)
);
INSERT INTO station_map (station_id, city, area) VALUES
  ('NL10236', 'Eindhoven',  'Genovevalaan'),       
  ('NL10237', 'Eindhoven',  'Noordbrabantlaan'),  
  ('NL10248', 'Nistelrode', 'Gagelstraat'),        


INSERT INTO `Role` (`name`)
SELECT 'admin' FROM DUAL WHERE NOT EXISTS (SELECT 1 FROM `Role` WHERE `name` = 'admin');
SET @role_id = (SELECT `role_id` FROM `Role` WHERE `name` = 'admin' LIMIT 1);

INSERT INTO `User` (`role_id`, `username`, `email`, `password_hash`)
SELECT @role_id, 'data_import', 'data_import@oasis.local', 'NO_LOGIN' FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM `User` WHERE `username` = 'data_import');
SET @user_id = (SELECT `user_id` FROM `User` WHERE `username` = 'data_import' LIMIT 1);

INSERT INTO `City` (`name`)
SELECT DISTINCT m.city FROM station_map m
WHERE NOT EXISTS (SELECT 1 FROM `City` c WHERE c.`name` = m.city);

INSERT INTO `Area` (`city_id`, `name`)
SELECT c.`city_id`, m.area
FROM station_map m
JOIN `City` c ON c.`name` = m.city
WHERE NOT EXISTS (SELECT 1 FROM `Area` a WHERE a.`city_id` = c.`city_id` AND a.`name` = m.area);

INSERT INTO `Device` (`area_id`, `user_id`, `hardware`, `installed_at`)
SELECT a.`area_id`, @user_id, CONCAT('RIVM station ', m.station_id), '2017-01-01 00:00:00'
FROM station_map m
JOIN `City` c ON c.`name` = m.city
JOIN `Area` a ON a.`city_id` = c.`city_id` AND a.`name` = m.area
WHERE NOT EXISTS (SELECT 1 FROM `Device` d WHERE d.`hardware` = CONCAT('RIVM station ', m.station_id));


DELETE r FROM `Reading` r
JOIN `Device` d ON d.`device_id` = r.`device_id`
WHERE d.`hardware` LIKE 'RIVM station %';


INSERT INTO `Reading`
  (`device_id`, `pm_1`, `pm_2_5`, `pm_10`, `temperature`, `humidity`, `pressure`, `measured_at`)
SELECT d.`device_id`, NULL, ROUND(pm.pm_2_5), ROUND(pm.pm_10),
       ROUND(w.temperature_c), w.humidity, ROUND(w.pressure_hpa), pm.hour_end_utc
FROM (
  SELECT p.station_id,
         p.end_utc1 - INTERVAL 1 HOUR AS hour_end_utc,
         MAX(CASE WHEN p.component = 'PM2.5' THEN p.value END) AS pm_2_5,
         MAX(CASE WHEN p.component = 'PM10'  THEN p.value END) AS pm_10
  FROM raw_pm_hourly p
  JOIN station_map m ON m.station_id = p.station_id
  WHERE p.value IS NOT NULL AND p.value >= 0
  GROUP BY p.station_id, p.end_utc1
) AS pm
JOIN `Device` d ON d.`hardware` = CONCAT('RIVM station ', pm.station_id)
LEFT JOIN raw_knmi_eindhoven_hourly_2016_2026 w ON w.timestamp_utc = pm.hour_end_utc;

SET SQL_SAFE_UPDATES = 1;


SELECT d.`hardware`, COUNT(*) AS readings,
       MIN(r.`measured_at`) AS first_hour, MAX(r.`measured_at`) AS last_hour,
       SUM(r.`pm_2_5` IS NOT NULL) AS with_pm_2_5,
       SUM(r.`pm_10` IS NOT NULL)  AS with_pm_10,
       SUM(r.`temperature` IS NOT NULL) AS with_weather
FROM `Reading` r
JOIN `Device` d ON d.`device_id` = r.`device_id`
WHERE d.`hardware` LIKE 'RIVM station %'
GROUP BY d.`hardware`;


SELECT station_id,
       SUM(YEAR(start_utc1) = 2017) AS y2017, SUM(YEAR(start_utc1) = 2018) AS y2018,
       SUM(YEAR(start_utc1) = 2019) AS y2019, SUM(YEAR(start_utc1) = 2020) AS y2020,
       SUM(YEAR(start_utc1) = 2021) AS y2021, SUM(YEAR(start_utc1) = 2022) AS y2022,
       SUM(YEAR(start_utc1) = 2023) AS y2023, SUM(YEAR(start_utc1) = 2024) AS y2024,
       SUM(YEAR(start_utc1) = 2025) AS y2025
FROM raw_pm_hourly
WHERE component = 'PM2.5'
GROUP BY station_id
ORDER BY station_id;