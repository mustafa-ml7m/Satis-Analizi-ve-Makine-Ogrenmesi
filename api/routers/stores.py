from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from api.deps import DB
from api.schemas import Sale, Store, StoreType
from sales.config import START, TEST
from sales.repository import rows

router = APIRouter(prefix="/stores",tags=["Mağazalar"])
SQL = """SELECT s.*,t.code AS store_type,a.code AS assortment,a.description AS assortment_name,
 p.months_label AS promo_interval,
 (SELECT SUM(sales) FROM daily_sales d WHERE d.store_id=s.store_id) AS total_sales,
 (SELECT AVG(sales) FROM daily_sales d WHERE d.store_id=s.store_id AND is_open=1) AS daily_average
 FROM stores s JOIN store_types t USING(store_type_id)
 JOIN assortment_types a USING(assortment_id) LEFT JOIN promo_intervals p USING(promo_interval_id) """


@router.get("",response_model=list[Store])
def stores(c:DB,store_type:StoreType|None=None,assortment:Literal["a","b","c"]|None=None,
           limit:int=Query(100,ge=1,le=1115),offset:int=Query(0,ge=0)):
    return rows(c,SQL+"""WHERE (:t IS NULL OR t.code=:t) AND (:a IS NULL OR a.code=:a)
                ORDER BY s.store_id LIMIT :n OFFSET :o""",t=store_type,a=assortment,n=limit,o=offset)


@router.get("/{store_id}",response_model=Store)
def detail(c:DB,store_id:int):
    data = rows(c,SQL+"WHERE s.store_id=:sid",sid=store_id)
    if not data:
        raise HTTPException(404,"Mağaza bulunamadı.")
    return data[0]


@router.get("/{store_id}/history",response_model=list[Sale])
def history(c:DB,store_id:int,start:date=START,end:date=TEST[2]):
    return rows(c,"""SELECT sales_date,sales,is_open,promo,day_of_week,holiday_type
        FROM v_sales_features WHERE store_id=:sid AND sales_date BETWEEN :start AND :end
        ORDER BY sales_date""",sid=store_id,start=start,end=end)
