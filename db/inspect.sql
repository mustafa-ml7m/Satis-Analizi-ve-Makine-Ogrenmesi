USE sales_forecast;
SHOW FULL TABLES;
SELECT COUNT(*) AS sales_rows,COUNT(DISTINCT store_id) AS stores,
       MIN(sales_date) AS first_day,MAX(sales_date) AS last_day FROM daily_sales;
SELECT * FROM v_sales_features WHERE store_id=1 ORDER BY sales_date DESC LIMIT 10;
SELECT JSON_PRETTY(doc) AS sample_document FROM sales_docs LIMIT 1;
SELECT COUNT(*) AS plan_rows,COUNT(DISTINCT store_id) AS plan_stores FROM planned_store_days;
SELECT COUNT(*) AS feature_rows FROM v_sales_features;
SELECT COUNT(*) AS document_rows FROM sales_docs;
SELECT run_id,algorithm,data_source,hyperparams,cv_rmspe_mean,rmspe,mae,rmse,mape,wape,r2,
       baseline_improvement_pct,target_met,interval_coverage_test,is_active FROM model_runs;
SELECT algorithm,params,fold_no,val_start,val_end,rmspe,mae FROM cv_results ORDER BY id;
SELECT fallback_level,COUNT(*) AS n FROM backtest_predictions b
JOIN model_runs m USING(run_id) WHERE m.batch_id=(SELECT batch_id FROM model_runs WHERE is_active)
AND m.algorithm='seasonal_naive' GROUP BY fallback_level;
SELECT * FROM v_active_forecasts ORDER BY store_id,forecast_date LIMIT 15;
SELECT scenario_id,store_id,run_id,total_predicted,input_payload FROM scenario_forecasts
ORDER BY scenario_id DESC LIMIT 5;
SELECT experiment,storage_type,COUNT(*) AS n,AVG(duration_ms),STDDEV_POP(duration_ms)
FROM benchmark_results GROUP BY experiment,storage_type;
SELECT * FROM benchmark_results WHERE repetition=1;
