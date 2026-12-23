CREATE INDEX ix_store_segment ON stores(store_type_id,assortment_id);
CREATE INDEX ix_forecast_date ON forecasts(run_id,forecast_date);
CREATE INDEX ix_backtest_date ON backtest_predictions(run_id,sales_date);
CREATE INDEX ix_active ON model_runs(is_active);
CREATE INDEX ix_cv_batch ON cv_results(batch_id,fold_no);
-- Foreign keys already provide store-leading and calendar indexes.
