from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException

from api.deps import DB
from api.schemas import Overview, Point, Segment, StoreType
from sales.config import START, TEST
from sales.repository import one, rows

router = APIRouter(prefix="/stats",tags=["Satışlar"])
BASE = """ FROM daily_sales d JOIN stores s USING(store_id)
JOIN store_types t USING(store_type_id) JOIN assortment_types a USING(assortment_id)
JOIN holiday_types h USING(holiday_type_id)
WHERE (:typ IS NULL OR t.code=:typ) """
DATES = " AND d.sales_date BETWEEN :start AND :end "


def filters(store_type,start,end):
    if end<start:
        raise HTTPException(422,"Geçersiz tarih aralığı.")
    return dict(typ=store_type,start=start,end=end)


@router.get("/overview",response_model=Overview)
def overview(c:DB,store_type:StoreType|None=None,start:date=START,end:date=TEST[2]):
    p = filters(store_type,start,end)
    result = one(c,"""SELECT COALESCE(SUM(sales),0) AS total_sales,
        COALESCE(SUM(sales)/NULLIF(COUNT(DISTINCT sales_date),0),0) AS daily_average,
        COUNT(DISTINCT d.store_id) AS n_stores,
        AVG(IF(is_open AND promo,sales,NULL))/NULLIF(AVG(IF(is_open AND NOT promo,sales,NULL)),0)-1
        AS promo_difference,(SELECT rmspe FROM model_runs WHERE is_active=1) AS rmspe"""+BASE+DATES,**p)
    growth = one(c,"""WITH paired AS (
        SELECT d.store_id,SUM(IF(YEAR(sales_date)=2015,sales,0)) AS now_sales,
        SUM(IF(YEAR(sales_date)=2014,sales,0)) AS prior_sales"""+BASE+"""
        AND (sales_date BETWEEN '2014-01-01' AND '2014-07-31'
        OR sales_date BETWEEN '2015-01-01' AND '2015-07-31')
        GROUP BY d.store_id HAVING COUNT(*)=424)
        SELECT COUNT(*) AS n_stores_compared,212 AS n_days,
        (SELECT COUNT(*) FROM stores s JOIN store_types t USING(store_type_id)
         WHERE :typ IS NULL OR t.code=:typ)-COUNT(*) AS excluded_stores,
        SUM(now_sales)/NULLIF(SUM(prior_sales),0)-1 AS growth FROM paired""",typ=store_type)
    return result|growth


@router.get("/timeseries",response_model=list[Point])
def timeseries(c:DB,granularity:Literal["day","week","month"]="week",
               store_type:StoreType|None=None,scope:Literal["all","forecast_stores"]="all",
               start:date=START,end:date=TEST[2]):
    period = {"day":"sales_date","week":"DATE_SUB(sales_date,INTERVAL WEEKDAY(sales_date) DAY)",
              "month":"DATE_SUB(sales_date,INTERVAL (DAY(sales_date)-1) DAY)"}[granularity]
    restriction = (" AND EXISTS (SELECT 1 FROM planned_store_days p WHERE p.store_id=d.store_id)"
                   if scope=="forecast_stores" else "")
    return rows(c,f"""SELECT {period} AS period,SUM(sales) AS total_sales,
                COUNT(DISTINCT d.store_id) AS n_stores,
                SUM(sales)/COUNT(DISTINCT d.store_id) AS per_store"""+BASE+DATES+restriction+
                " GROUP BY period ORDER BY period",**filters(store_type,start,end))


@router.get("/breakdown",response_model=list[Segment])
def breakdown(c:DB,dimension:Literal["store_type","assortment","day_of_week","month","year_month",
              "promo","holiday"],store_type:StoreType|None=None,start:date=START,end:date=TEST[2]):
    field = {"store_type":"t.code","assortment":"a.code","day_of_week":"WEEKDAY(sales_date)+1",
             "month":"MONTH(sales_date)","year_month":"DATE_FORMAT(sales_date,'%Y-%m')",
             "promo":"promo","holiday":"h.description"}[dimension]
    return rows(c,f"""SELECT CAST({field} AS CHAR) AS label,SUM(sales) AS total_sales,
        AVG(sales) AS average,COUNT(DISTINCT d.store_id) AS n_stores"""+BASE+DATES+
        " GROUP BY label ORDER BY label",**filters(store_type,start,end))
