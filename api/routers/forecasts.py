from fastapi import APIRouter

from api.deps import DB
from api.schemas import Forecasts, Granularity, StoreType, Summary
from sales.repository import one, rows

router = APIRouter(prefix="/forecasts",tags=["Tahminler"])
WARN = "Bu mağaza için ileri tarih planı yok. Gelecek tahmini üretilmedi. Senaryo Analizi varsayımlarla tahmin yapabilir."
FILTER = " WHERE (:typ IS NULL OR store_type=:typ) "


@router.get("",response_model=Forecasts)
def forecasts(c:DB,store_id:int|None=None,granularity:Granularity="day",store_type:StoreType|None=None):
    date = ("forecast_date" if granularity=="day" else
            "DATE_SUB(forecast_date,INTERVAL WEEKDAY(forecast_date) DAY)")
    result = rows(c,f"""SELECT {date} AS period,SUM(predicted_sales) AS total_sales,
        SUM(lower_bound) AS lower_bound,SUM(upper_bound) AS upper_bound,
        COUNT(DISTINCT store_id) AS n_stores,SUM(predicted_sales)/COUNT(DISTINCT store_id) AS per_store,
        MAX(promo) AS promo FROM v_active_forecasts"""+FILTER+"""
        AND (:sid IS NULL OR store_id=:sid) GROUP BY period ORDER BY period""",sid=store_id,typ=store_type)
    warning = None
    if not result:
        planned = one(c,"SELECT store_id FROM planned_store_days WHERE store_id=:s LIMIT 1",s=store_id)
        warning = WARN if store_id and not planned else "Önce pipeline'ı çalıştırın."
    return dict(points=result,coverage_warning=warning)


PAIRED = """WITH f AS (
 SELECT store_id,store_type,SUM(predicted_sales) AS predicted,COUNT(*) AS n_days
 FROM v_active_forecasts """+FILTER+""" GROUP BY store_id,store_type),
 h AS (SELECT store_id,
 SUM(IF(sales_date BETWEEN '2014-08-02' AND '2014-09-18',sales,0)) AS prev_year,
 SUM(IF(sales_date BETWEEN '2015-06-14' AND '2015-07-31',sales,0)) AS recent
 FROM daily_sales WHERE sales_date BETWEEN '2014-08-02' AND '2014-09-18'
 OR sales_date BETWEEN '2015-06-14' AND '2015-07-31'
 GROUP BY store_id HAVING COUNT(*)=96),
 paired AS (SELECT f.*,h.prev_year,h.recent,f.predicted/NULLIF(h.prev_year,0)-1 AS change_rate
 FROM f LEFT JOIN h ON h.store_id=f.store_id AND f.n_days=48) """


@router.get("/summary", response_model=Summary)
def summary(c:DB,store_type:StoreType|None=None):
    result = one(c,PAIRED+"""SELECT COUNT(*) AS n_stores,COUNT(prev_year) AS n_stores_compared,
        COUNT(*)-COUNT(prev_year) AS excluded_stores,COALESCE(MAX(n_days),0) AS n_days,
        SUM(predicted) AS total,SUM(IF(prev_year IS NOT NULL,predicted,NULL)) AS matched_total,
        SUM(prev_year) AS prior_total,SUM(recent) AS recent_total FROM paired""",typ=store_type)
    result["comparison_period"] = dict(forecast=["2015-08-01","2015-09-17"],
        prior=["2014-08-02","2014-09-18"],recent=["2015-06-14","2015-07-31"])
    result["store_summaries"] = rows(c,PAIRED+"SELECT * FROM paired ORDER BY store_id",typ=store_type)
    result["store_type_weekly"] = rows(c,"""SELECT store_type,
        DATE_SUB(forecast_date,INTERVAL WEEKDAY(forecast_date) DAY) AS period,
        SUM(predicted_sales) AS predicted FROM v_active_forecasts"""+FILTER+
        " GROUP BY store_type,period ORDER BY period",typ=store_type)
    return result
