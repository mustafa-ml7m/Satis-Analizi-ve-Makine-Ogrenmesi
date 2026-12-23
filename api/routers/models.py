from typing import Literal

from fastapi import APIRouter, Query

from api.deps import DB
from api.schemas import Backtest, Error, Granularity, Importance, Model, Validation
from sales.repository import active, rows

router = APIRouter(prefix="/models",tags=["Modeller"])


@router.get("",response_model=list[Model])
def models(c:DB):
    return rows(c,"SELECT * FROM model_runs ORDER BY run_id DESC")


@router.get("/active",response_model=Model|None)
def current(c:DB):
    return active(c)


@router.get("/cv-results",response_model=list[Validation])
def cv(c:DB):
    return rows(c,"""SELECT r.* FROM cv_results r JOIN model_runs m
        ON m.batch_id=r.batch_id AND m.is_active=1 ORDER BY r.fold_no,r.id""")


@router.get("/{run_id}/backtest",response_model=list[Backtest])
def backtest(c:DB,run_id:int,store_id:int|None=None,granularity:Granularity="day"):
    date = ("sales_date" if granularity=="day" else
            "DATE_SUB(sales_date,INTERVAL WEEKDAY(sales_date) DAY)")
    return rows(c,f"""SELECT {date} AS period,SUM(actual_sales) AS actual_sales,
        SUM(predicted_sales) AS predicted_sales,SUM(actual_sales-predicted_sales) AS residual,
        COUNT(DISTINCT store_id) AS n_stores FROM backtest_predictions WHERE run_id=:run
        AND (:sid IS NULL OR store_id=:sid) GROUP BY period ORDER BY period""",run=run_id,sid=store_id)


@router.get("/{run_id}/feature-importances",response_model=list[Importance])
def importances(c:DB,run_id:int,top:int=Query(15,ge=1,le=100)):
    return rows(c,"""SELECT feature_name,importance,rank_no FROM feature_importances
        WHERE run_id=:run ORDER BY rank_no LIMIT :n""",run=run_id,n=top)


@router.get("/{run_id}/error-breakdown",response_model=list[Error])
def errors(c:DB,run_id:int,dimension:Literal["store_type","day_of_week"]="store_type"):
    field = "t.code" if dimension=="store_type" else "WEEKDAY(b.sales_date)+1"
    return rows(c,f"""SELECT CAST({field} AS CHAR) AS label,
        SQRT(AVG(POW((actual_sales-predicted_sales)/actual_sales,2))) AS rmspe,
        COUNT(DISTINCT b.store_id) AS n_stores
        FROM backtest_predictions b JOIN stores s USING(store_id)
        JOIN store_types t USING(store_type_id) WHERE run_id=:run
        GROUP BY label ORDER BY label""",run=run_id)
