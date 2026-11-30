CREATE DATABASE IF NOT EXISTS oasis
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE oasis;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS `Prediction`;
DROP TABLE IF EXISTS `Reading`;
DROP TABLE IF EXISTS `Sensor`;
DROP TABLE IF EXISTS `Device`;
DROP TABLE IF EXISTS `User`;
DROP TABLE IF EXISTS `Area`;
DROP TABLE IF EXISTS `City`;
DROP TABLE IF EXISTS `Role`;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE `Role` (
  `role_id` INT NOT NULL AUTO_INCREMENT,
  `name`    VARCHAR(50) NOT NULL,
  PRIMARY KEY (`role_id`)
) ENGINE=InnoDB;

CREATE TABLE `City` (
  `city_id` INT NOT NULL AUTO_INCREMENT,
  `name`    VARCHAR(50) NOT NULL,
  PRIMARY KEY (`city_id`)
) ENGINE=InnoDB;

CREATE TABLE `User` (
  `user_id`       INT NOT NULL AUTO_INCREMENT,
  `role_id`       INT NOT NULL,
  `username`      VARCHAR(50)  NOT NULL,
  `email`         VARCHAR(250) NOT NULL,
  `password_hash` VARCHAR(250) NOT NULL,
  `last_login`    DATETIME NULL,
  `created_at`    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  CONSTRAINT `fk_user_role` FOREIGN KEY (`role_id`) REFERENCES `Role` (`role_id`)
) ENGINE=InnoDB;

CREATE TABLE `Area` (
  `area_id` INT NOT NULL AUTO_INCREMENT,
  `city_id` INT NOT NULL,
  `name`    VARCHAR(100) NOT NULL,
  PRIMARY KEY (`area_id`),
  CONSTRAINT `fk_area_city` FOREIGN KEY (`city_id`) REFERENCES `City` (`city_id`)
) ENGINE=InnoDB;

CREATE TABLE `Device` (
  `device_id`    INT NOT NULL AUTO_INCREMENT,
  `area_id`      INT NOT NULL,
  `user_id`      INT NOT NULL,
  `hardware`     VARCHAR(100) NOT NULL,
  `installed_at` DATETIME NOT NULL,
  PRIMARY KEY (`device_id`),
  CONSTRAINT `fk_device_area` FOREIGN KEY (`area_id`) REFERENCES `Area` (`area_id`),
  CONSTRAINT `fk_device_user` FOREIGN KEY (`user_id`) REFERENCES `User` (`user_id`)
) ENGINE=InnoDB;

CREATE TABLE `Reading` (
  `reading_id`  INT NOT NULL AUTO_INCREMENT,
  `device_id`   INT NOT NULL,
  `pm_1`        INT NULL,
  `pm_2_5`      INT NULL,
  `pm_10`       INT NULL,
  `temperature` INT NULL,
  `humidity`    INT NULL,
  `pressure`    INT NULL,
  `measured_at` DATETIME NOT NULL,
  PRIMARY KEY (`reading_id`),
  CONSTRAINT `fk_reading_device` FOREIGN KEY (`device_id`) REFERENCES `Device` (`device_id`)
) ENGINE=InnoDB;