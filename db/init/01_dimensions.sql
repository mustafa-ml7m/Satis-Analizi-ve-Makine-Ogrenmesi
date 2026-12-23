SET NAMES utf8mb4;
CREATE TABLE store_types (
 store_type_id TINYINT UNSIGNED PRIMARY KEY,
 code CHAR(1) NOT NULL UNIQUE, description VARCHAR(50) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE assortment_types (
 assortment_id TINYINT UNSIGNED PRIMARY KEY,
 code CHAR(1) NOT NULL UNIQUE, description VARCHAR(50) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE promo_intervals (
 promo_interval_id TINYINT UNSIGNED PRIMARY KEY, months_label VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;
CREATE TABLE holiday_types (
 holiday_type_id TINYINT UNSIGNED PRIMARY KEY,
 code CHAR(1) NOT NULL UNIQUE, description VARCHAR(50) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE calendar (
 date_key DATE PRIMARY KEY, year SMALLINT NOT NULL, quarter TINYINT NOT NULL,
 month TINYINT NOT NULL, day TINYINT NOT NULL, week_of_year TINYINT NOT NULL,
 day_of_week TINYINT NOT NULL, is_weekend BOOLEAN NOT NULL
) ENGINE=InnoDB;
CREATE TABLE stores (
 store_id SMALLINT UNSIGNED PRIMARY KEY,
 store_type_id TINYINT UNSIGNED NOT NULL, assortment_id TINYINT UNSIGNED NOT NULL,
 competition_distance_m INT UNSIGNED, competition_open_date DATE,
 has_promo2 BOOLEAN NOT NULL, promo2_start_date DATE, promo_interval_id TINYINT UNSIGNED,
 FOREIGN KEY (store_type_id) REFERENCES store_types(store_type_id),
 FOREIGN KEY (assortment_id) REFERENCES assortment_types(assortment_id),
 FOREIGN KEY (promo_interval_id) REFERENCES promo_intervals(promo_interval_id)
) ENGINE=InnoDB;
