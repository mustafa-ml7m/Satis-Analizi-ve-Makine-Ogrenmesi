CREATE TABLE daily_sales (
 store_id SMALLINT UNSIGNED NOT NULL, sales_date DATE NOT NULL,
 sales INT UNSIGNED NOT NULL, customers INT UNSIGNED NOT NULL,
 is_open BOOLEAN NOT NULL, promo BOOLEAN NOT NULL,
 holiday_type_id TINYINT UNSIGNED NOT NULL, school_holiday BOOLEAN NOT NULL,
 PRIMARY KEY (store_id,sales_date),
 FOREIGN KEY (store_id) REFERENCES stores(store_id),
 INDEX ix_sales_date (sales_date),
 INDEX ix_sales_holiday (holiday_type_id),
 FOREIGN KEY (sales_date) REFERENCES calendar(date_key),
 FOREIGN KEY (holiday_type_id) REFERENCES holiday_types(holiday_type_id)
) ENGINE=InnoDB;
CREATE TABLE planned_store_days (
 plan_id INT UNSIGNED NOT NULL UNIQUE,
 store_id SMALLINT UNSIGNED NOT NULL, plan_date DATE NOT NULL,
 is_open BOOLEAN, promo BOOLEAN NOT NULL,
 holiday_type_id TINYINT UNSIGNED NOT NULL, school_holiday BOOLEAN NOT NULL,
 PRIMARY KEY (store_id,plan_date),
 FOREIGN KEY (store_id) REFERENCES stores(store_id),
 FOREIGN KEY (plan_date) REFERENCES calendar(date_key),
 FOREIGN KEY (holiday_type_id) REFERENCES holiday_types(holiday_type_id)
) ENGINE=InnoDB;
