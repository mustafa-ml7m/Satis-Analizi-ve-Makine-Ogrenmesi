CREATE TABLE model_runs (
 run_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY, run_uuid CHAR(36) NOT NULL UNIQUE,
 batch_id CHAR(36) NOT NULL, algorithm VARCHAR(40) NOT NULL,
 data_source ENUM('relational','json') NOT NULL, hyperparams JSON NOT NULL,
 train_start DATE NOT NULL, train_end DATE NOT NULL, test_start DATE NOT NULL, test_end DATE NOT NULL,
 n_train INT UNSIGNED NOT NULL, n_test INT UNSIGNED NOT NULL,
 mae DECIMAL(12,3), rmse DECIMAL(12,3), rmspe DECIMAL(8,5), mape DECIMAL(8,5),
 wape DECIMAL(8,5), r2 DECIMAL(8,5),
 cv_rmspe_mean DECIMAL(12,9), cv_rmspe_std DECIMAL(12,9),
 residual_q10 DECIMAL(8,5), residual_q90 DECIMAL(8,5), interval_coverage_test DECIMAL(6,4),
 baseline_improvement_pct DECIMAL(7,3), target_met BOOLEAN,
 fetch_ms DECIMAL(12,2), preprocess_ms DECIMAL(12,2), train_ms DECIMAL(12,2), predict_ms DECIMAL(12,2),
 model_path VARCHAR(255), is_active BOOLEAN NOT NULL DEFAULT FALSE,
 active_slot TINYINT GENERATED ALWAYS AS (IF(is_active,1,NULL)) STORED UNIQUE,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE cv_results (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY, batch_id CHAR(36) NOT NULL,
 algorithm VARCHAR(40) NOT NULL, data_source ENUM('relational','json') NOT NULL, params JSON NOT NULL,
 fold_no TINYINT NOT NULL, train_end DATE NOT NULL, val_start DATE NOT NULL, val_end DATE NOT NULL,
 n_val_dates SMALLINT NOT NULL, n_val_rows INT NOT NULL, rmspe DECIMAL(12,9), mae DECIMAL(12,3),
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, CHECK(n_val_dates=48)
) ENGINE=InnoDB;
CREATE TABLE backtest_predictions (
 run_id INT UNSIGNED NOT NULL, store_id SMALLINT UNSIGNED NOT NULL, sales_date DATE NOT NULL,
 actual_sales INT NOT NULL, predicted_sales DECIMAL(12,2) NOT NULL,
 abs_pct_error DECIMAL(12,5) NOT NULL, fallback_level TINYINT,
 PRIMARY KEY (run_id,store_id,sales_date),
 FOREIGN KEY (run_id) REFERENCES model_runs(run_id),
 FOREIGN KEY (store_id,sales_date) REFERENCES daily_sales(store_id,sales_date)
) ENGINE=InnoDB;
CREATE TABLE forecasts (
 forecast_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, run_id INT UNSIGNED NOT NULL,
 store_id SMALLINT UNSIGNED NOT NULL, forecast_date DATE NOT NULL,
 predicted_sales DECIMAL(12,2) NOT NULL, lower_bound DECIMAL(12,2) NOT NULL,
 upper_bound DECIMAL(12,2) NOT NULL, is_open BOOLEAN NOT NULL, promo BOOLEAN NOT NULL,
 fallback_level TINYINT, generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(run_id,store_id,forecast_date),
 FOREIGN KEY (run_id) REFERENCES model_runs(run_id),
 FOREIGN KEY (store_id,forecast_date) REFERENCES planned_store_days(store_id,plan_date),
 CHECK (lower_bound>=0 AND lower_bound<=predicted_sales AND predicted_sales<=upper_bound),
 CHECK (is_open OR upper_bound=0)
) ENGINE=InnoDB;
CREATE TABLE feature_importances (
 run_id INT UNSIGNED NOT NULL, feature_name VARCHAR(100) NOT NULL,
 importance DECIMAL(12,6) NOT NULL, rank_no SMALLINT NOT NULL,
 PRIMARY KEY(run_id,feature_name), FOREIGN KEY(run_id) REFERENCES model_runs(run_id)
) ENGINE=InnoDB;
CREATE TABLE scenario_forecasts (
 scenario_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, run_id INT UNSIGNED NOT NULL,
 store_id SMALLINT UNSIGNED NOT NULL, start_date DATE NOT NULL, horizon_days SMALLINT NOT NULL,
 promo_policy ENUM('plan','all_on','all_off') NOT NULL, input_payload JSON NOT NULL,
 result_payload JSON NOT NULL, total_predicted DECIMAL(14,2) NOT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (run_id) REFERENCES model_runs(run_id), FOREIGN KEY (store_id) REFERENCES stores(store_id),
 CHECK (horizon_days BETWEEN 7 AND 48)
) ENGINE=InnoDB;
CREATE TABLE benchmark_results (
 id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY, experiment VARCHAR(60) NOT NULL,
 storage_type ENUM('relational','json','json_indexed') NOT NULL, repetition SMALLINT NOT NULL,
 duration_ms DECIMAL(12,3), row_count INT, extra JSON NOT NULL,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
