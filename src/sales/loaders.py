import logging
from time import perf_counter

import pandas as pd
from sqlalchemy import text

from .config import FUTURE

KEY = ["store_id","sales_date"]
JSON_QUERY = """SELECT j.*, c.year,c.quarter,c.month,c.day,c.week_of_year,c.day_of_week,c.is_weekend
FROM sales_docs d JOIN JSON_TABLE(d.doc, '$' COLUMNS (
 store_id INT PATH '$.store.id', sales_date DATE PATH '$.date',
 sales INT PATH '$.metrics.sales', is_open INT PATH '$.flags.open',
 promo INT PATH '$.flags.promo', holiday_type CHAR(1) PATH '$.flags.state_holiday',
 school_holiday INT PATH '$.flags.school_holiday',
 store_type CHAR(1) PATH '$.store.type', assortment CHAR(1) PATH '$.store.assortment',
 competition_distance_m INT PATH '$.store.competition_distance_m' NULL ON EMPTY,
 competition_open_date DATE PATH '$.store.competition_open_date' NULL ON EMPTY,
 has_promo2 INT PATH '$.store.promo2.active',
 promo2_start_date DATE PATH '$.store.promo2.start_date' NULL ON EMPTY,
 promo_interval VARCHAR(20) PATH '$.store.promo2.interval' NULL ON EMPTY
)) AS j ON TRUE JOIN calendar c ON c.date_key=j.sales_date"""
REL_QUERY = "SELECT * FROM v_sales_features"


def normalize(frame):
    for k in ("sales_date","competition_open_date","promo2_start_date"):
        frame[k] = pd.to_datetime(frame[k]).astype("datetime64[ns]")
    for k in ("promo_interval","holiday_type","store_type","assortment"):
        frame[k] = frame[k].astype("string")
    frame["competition_distance_m"] = frame.competition_distance_m.astype(float)
    return frame.sort_values(KEY,ignore_index=True)


def read(c, sql, params):
    query = text(sql).execution_options(stream_results=True)
    frames = list(pd.read_sql(query,c,params=params,chunksize=200_000))
    return pd.concat(frames,ignore_index=True)


def verify_keys(data, expected):
    keys = pd.MultiIndex.from_frame(data[KEY])
    truth = pd.MultiIndex.from_frame(expected[KEY])
    if not keys.is_unique or not keys.equals(truth):
        logging.error("Eksik %s fazla %s yinelenen %s", truth.difference(keys)[:5],
                      keys.difference(truth)[:5],keys[keys.duplicated()][:5])
        raise ValueError("Mağaza-gün anahtarları eşleşmiyor.")


def load(engine, source, end=FUTURE[0], filtered=True, sample=0):
    query = {"relational": REL_QUERY, "json": JSON_QUERY}[source]
    where = " WHERE sales_date<=:end"
    params = {"end":end}
    if filtered:
        where += " AND is_open=1 AND sales>0"
    if sample:
        where += " AND store_id<=:n"
        params["n"] = sample
    start = perf_counter()
    with engine.connect() as c:
        data = read(c, query+where,params)
    elapsed = (perf_counter()-start)*1000
    data = normalize(data)
    with engine.connect() as c:
        expected = read(c, "SELECT store_id,sales_date FROM daily_sales"+where+
                        " ORDER BY store_id,sales_date",params)
    expected["sales_date"] = pd.to_datetime(expected.sales_date).astype("datetime64[ns]")
    verify_keys(data,expected)
    return data,elapsed


def relational_loader(engine, **kwargs):
    return load(engine,"relational",**kwargs)


def json_loader(engine, **kwargs):
    return load(engine,"json",**kwargs)


def plan_loader(engine):
    with engine.connect() as c:
        plan = normalize(read(c,"SELECT * FROM v_plan_features",{}))
    if (len(plan)!=41088 or plan.store_id.nunique()!=856 or
            plan.sales_date.nunique()!=48 or plan.duplicated(KEY).any() or
            (plan.sales_date.min().date(),plan.sales_date.max().date())!=FUTURE[1:]):
        raise ValueError("Plan kapsamı hatalı.")
    return plan
