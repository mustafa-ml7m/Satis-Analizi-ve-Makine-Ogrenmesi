CREATE VIEW v_sales_features AS
SELECT f.store_id, f.sales_date AS sales_date, f.sales, f.is_open, f.promo,
 h.code AS holiday_type, f.school_holiday, t.code AS store_type, a.code AS assortment,
 s.competition_distance_m, s.competition_open_date, s.has_promo2, s.promo2_start_date,
 p.months_label AS promo_interval, c.year,c.quarter,c.month,c.day,c.week_of_year,c.day_of_week,c.is_weekend
FROM daily_sales f
INNER JOIN stores s ON s.store_id=f.store_id
INNER JOIN store_types t ON t.store_type_id=s.store_type_id
INNER JOIN assortment_types a ON a.assortment_id=s.assortment_id
INNER JOIN calendar c ON c.date_key=f.sales_date
INNER JOIN holiday_types h ON h.holiday_type_id=f.holiday_type_id
LEFT JOIN promo_intervals p ON p.promo_interval_id=s.promo_interval_id;

CREATE VIEW v_plan_features AS
SELECT f.store_id, f.plan_date AS sales_date, f.is_open, f.promo,
 h.code AS holiday_type, f.school_holiday, t.code AS store_type, a.code AS assortment,
 s.competition_distance_m, s.competition_open_date, s.has_promo2, s.promo2_start_date,
 p.months_label AS promo_interval, c.year,c.quarter,c.month,c.day,c.week_of_year,c.day_of_week,c.is_weekend
FROM planned_store_days f
INNER JOIN stores s ON s.store_id=f.store_id
INNER JOIN store_types t ON t.store_type_id=s.store_type_id
INNER JOIN assortment_types a ON a.assortment_id=s.assortment_id
INNER JOIN calendar c ON c.date_key=f.plan_date
INNER JOIN holiday_types h ON h.holiday_type_id=f.holiday_type_id
LEFT JOIN promo_intervals p ON p.promo_interval_id=s.promo_interval_id;

CREATE VIEW v_store_monthly_sales AS
SELECT store_id, EXTRACT(YEAR_MONTH FROM sales_date) AS month_key,
 SUM(sales) AS total_sales, AVG(sales) AS avg_sales FROM daily_sales
GROUP BY store_id,EXTRACT(YEAR_MONTH FROM sales_date);

CREATE VIEW v_active_forecasts AS
SELECT f.*,t.code AS store_type,a.code AS assortment FROM forecasts f
JOIN model_runs m ON m.run_id=f.run_id AND m.is_active=1
JOIN stores s ON s.store_id=f.store_id
JOIN store_types t ON t.store_type_id=s.store_type_id
JOIN assortment_types a ON a.assortment_id=s.assortment_id;
