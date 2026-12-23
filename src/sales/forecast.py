import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .baseline import SeasonalNaive
from .features import FEATURES, apply_frozen, engineering
from .metrics import interval

LABEL = "Modelin tahmin ettiği promosyon farkı (nedensel kanıt değildir)"
ASSUMPTIONS = ["Eksik günlerde geçmişte aynı günün açık olma oranı %50'yi aşarsa mağaza açık.",
               "Bu günlerde resmî tatil ve okul tatili yok kabul edildi.",
               "Plan politikası eksik günlerde promosyonu kapalı kabul eder."]


def load_bundle(record):
    import joblib
    path = Path("models")/f"run_{record['run_id']}.joblib"
    if path.as_posix()!=record["model_path"]:
        raise ValueError("Geçersiz model yolu.")
    model = joblib.load(path)
    if model["batch"]!=record["batch_id"]:
        raise ValueError("Model sürümü uyumsuz.")
    return model


def predict_days(bundle,frame):
    d = apply_frozen(engineering(frame),bundle["stats"])
    opened = d.is_open.eq(1)
    x = d[opened]
    out = d[["store_id","sales_date","is_open","promo"]].copy()
    cols = ["lower_bound","predicted_sales","upper_bound"]
    out[cols] = 0.
    out["fallback_level"] = pd.Series(None,index=out.index,dtype=object)
    if len(x):
        model = bundle["model"]
        if isinstance(model,SeasonalNaive):
            log_y,levels = model.predict_levels(x)
            out.loc[opened,"fallback_level"] = levels
        else:
            log_y = model.predict(x[FEATURES])
        out.loc[opened,cols] = np.column_stack(interval(log_y,bundle["q"])).round(2)
    out["fallback_level"] = out.fallback_level.where(out.fallback_level.notna(),None)
    out["forecast_date"] = out.pop("sales_date").dt.strftime("%Y-%m-%d")
    return out


def forecast(engine):
    from sqlalchemy import text

    from .loaders import plan_loader
    from .repository import active, insert
    with engine.connect() as c:
        run = active(c)
    if not run:
        raise RuntimeError("Önce modeli eğitin.")
    rid = run["run_id"]
    result = predict_days(load_bundle(run),plan_loader(engine)).assign(run_id=rid)
    with engine.begin() as c:
        c.execute(text("DELETE FROM forecasts WHERE run_id=:id"),{"id":rid})
        insert(c,"forecasts",result.to_dict("records"))
        if c.scalar(text("SELECT COUNT(*) FROM forecasts WHERE run_id=:id"),{"id":rid})!=41088:
            raise ValueError("Eksik tahmin.")
    print("Tahminler",rid,len(result))


SCENARIO = """SELECT s.store_id,c.date_key AS sales_date,c.year,c.month,c.day,c.day_of_week,
 c.quarter,c.week_of_year,c.is_weekend,t.code AS store_type,a.code AS assortment,
 s.has_promo2,s.promo2_start_date,p.months_label AS promo_interval,s.competition_open_date,
 s.competition_distance_m, f.plan_id IS NOT NULL AS planned,
 COALESCE(f.is_open,h.open_ratio>0.5,0) AS is_open, COALESCE(f.promo,0) AS promo,
 COALESCE(ht.code,'0') AS holiday_type,COALESCE(f.school_holiday,0) AS school_holiday
 FROM stores s CROSS JOIN calendar c
 JOIN store_types t ON t.store_type_id=s.store_type_id
 JOIN assortment_types a ON a.assortment_id=s.assortment_id
 LEFT JOIN promo_intervals p ON p.promo_interval_id=s.promo_interval_id
 LEFT JOIN planned_store_days f ON f.store_id=s.store_id AND f.plan_date=c.date_key
 LEFT JOIN holiday_types ht ON ht.holiday_type_id=f.holiday_type_id
 LEFT JOIN (SELECT WEEKDAY(sales_date)+1 AS dow,AVG(is_open) AS open_ratio
 FROM daily_sales WHERE store_id=:sid GROUP BY WEEKDAY(sales_date)+1) h ON h.dow=c.day_of_week
 WHERE s.store_id=:sid AND c.date_key BETWEEN :start AND :end ORDER BY c.date_key"""


def simulate(bundle,frame,policy):
    covered = frame.planned.sum()
    scope = "full" if covered==len(frame) else "partial" if covered else "none"
    on = predict_days(bundle,frame.assign(promo=1))
    off = predict_days(bundle,frame.assign(promo=0))
    days = predict_days(bundle,frame) if policy=="plan" else (on if policy=="all_on" else off)
    diff = on.predicted_sales.sum()-off.predicted_sales.sum()
    return dict(plan_coverage=scope,assumptions=[] if scope=="full" else ASSUMPTIONS,
                promo_difference=round(float(diff),2),promo_difference_label=LABEL,
                total_predicted=round(float(days.predicted_sales.sum()),2),
                days=days.to_dict("records"))


def scenario(c,run_id,bundle,request):
    from sqlalchemy import text

    from .loaders import normalize
    from .repository import decode, insert, one
    df = pd.read_sql(text(SCENARIO),c,params=dict(sid=request.store_id,start=request.start_date,
                     end=request.start_date+timedelta(days=request.horizon_days-1)))
    if df.empty:
        raise LookupError("Mağaza bulunamadı.")
    if len(df)!=request.horizon_days:
        raise ValueError("Takvim kapsamı aşıldı.")
    result = simulate(bundle,normalize(df),request.promo_policy)
    payload = request.model_dump(mode="json")
    inputs = dict(payload,plan_coverage=result["plan_coverage"],assumptions=result["assumptions"])
    sid = insert(c,"scenario_forecasts",[dict(**payload,run_id=run_id,input_payload=json.dumps(inputs),
                 result_payload=json.dumps(result,allow_nan=False),total_predicted=result["total_predicted"])])
    saved = one(c,"SELECT result_payload FROM scenario_forecasts WHERE scenario_id=:sid",sid=sid)
    return dict(scenario_id=sid,run_id=run_id,**decode(saved["result_payload"]))
