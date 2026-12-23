import json
from time import perf_counter

import numpy as np
from sqlalchemy import text

from .config import FUTURE
from .features import FEATURES, build_history_features, engineering, prep
from .loaders import JSON_QUERY, REL_QUERY, load, normalize, read
from .repository import active, insert, one, rows
from .selection import HGB

RANGE = [
    """SELECT sales FROM daily_sales WHERE store_id=:store AND sales_date BETWEEN :lo AND :hi""",
    """SELECT CAST(doc->>'$.metrics.sales' AS UNSIGNED) AS sales FROM sales_docs
       WHERE CAST(doc->>'$.store.id' AS UNSIGNED)=:store AND doc->>'$.date' BETWEEN :lo AND :hi""",
    """SELECT CAST(doc->>'$.metrics.sales' AS UNSIGNED) AS sales FROM sales_docs
       WHERE g_store_id=:store AND g_sales_date BETWEEN :lo AND :hi"""
]
MONTH = [
    """SELECT t.code,EXTRACT(YEAR_MONTH FROM f.sales_date) AS ym,SUM(f.sales)
       FROM daily_sales f JOIN stores s USING(store_id) JOIN store_types t USING(store_type_id)
       GROUP BY t.code,ym""",
    """SELECT doc->>'$.store.type' AS typ,EXTRACT(YEAR_MONTH FROM CAST(doc->>'$.date' AS DATE)) AS ym,
       SUM(CAST(doc->>'$.metrics.sales' AS UNSIGNED)) FROM sales_docs GROUP BY typ,ym""",
    """SELECT doc->>'$.store.type' AS typ,EXTRACT(YEAR_MONTH FROM g_sales_date) AS ym,
       SUM(CAST(doc->>'$.metrics.sales' AS UNSIGNED)) FROM sales_docs GROUP BY typ,ym"""
]
INDEX = "ix_docs_store_date"


def benchmark(engine,repeats=10):
    if repeats<1:
        raise ValueError("Tekrar sayısı pozitif olmalı.")
    with engine.connect() as c:
        model = active(c)
        if not model:
            raise RuntimeError("Önce train --source both çalıştırın.")
        if c.scalar(text("""SELECT COUNT(*) FROM information_schema.statistics
                    WHERE table_schema=DATABASE() AND table_name='sales_docs' AND index_name=:idx"""),
                    {"idx":INDEX}):
            c.execute(text(f"DROP INDEX {INDEX} ON sales_docs"))
    records = []
    for idx,source in enumerate(("relational","json","json_indexed")):
        print("Veri yapısı deneyi",source,flush=True)
        def add(experiment,rep,ms,n,**extra):
            records.append(dict(experiment=experiment,storage_type=source,repetition=rep,
                           duration_ms=ms,row_count=n,extra=json.dumps(extra,default=str)))
        with engine.connect() as c:
            if idx==2:
                c.execute(text(f"CREATE INDEX {INDEX} ON sales_docs(g_store_id,g_sales_date)"))
            c.execute(text("SET SESSION information_schema_stats_expiry=0"))
            tables = ("sales_docs" if idx else
                      "daily_sales,stores,calendar,store_types,assortment_types,holiday_types,promo_intervals")
            size = c.scalar(text("""SELECT SUM(data_length+index_length)/1048576
               FROM information_schema.tables WHERE table_schema=DATABASE()
               AND FIND_IN_SET(table_name,:names)"""),{"names":tables})
            add("storage_size_mb",1,None,1017209,mb=float(size),tables=tables)
        tasks = [("store_range_fetch",RANGE[idx],dict(store=1,lo="2015-01-01",hi="2015-03-31"),repeats),
                 ("monthly_aggregate",MONTH[idx],{},repeats)]
        if idx!=2:
            sql = [REL_QUERY,JSON_QUERY][idx]+" WHERE is_open=1 AND sales>0"
            tasks.append(("full_fetch",sql,{},5))
        for experiment,sql,params,n in tasks:
            with engine.connect() as c:
                explain = rows(c,"EXPLAIN "+sql,**params)
            for rep in range(n+1):
                with engine.connect() as c:
                    start = perf_counter()
                    frame = read(c,sql,params)
                    duration = (perf_counter()-start)*1000
                if rep:
                    add(experiment,rep,duration,len(frame),explain=explain)
            if experiment=="full_fetch":
                from pandas.testing import assert_frame_equal
                data = normalize(frame)
                reference,_ = load(engine,"relational")
                assert_frame_equal(data,reference)
                del reference
                for rep in range(repeats+1):
                    start = perf_counter()
                    d = engineering(data)
                    enriched = build_history_features(d,FUTURE[0],d)
                    matrix = prep(model["algorithm"]==HGB).fit_transform(enriched[FEATURES])
                    duration = (perf_counter()-start)*1000
                    if rep:
                        add("preprocess",rep,duration,len(matrix),features=int(matrix.shape[1]))
                    del matrix,d,enriched
                del data
                with engine.connect() as c:
                    m = one(c,"""SELECT rmspe,mae,n_test FROM model_runs
                            WHERE batch_id=:b AND algorithm=:a AND data_source=:s
                            ORDER BY run_id DESC LIMIT 1""",b=model["batch_id"],a=model["algorithm"],s=source)
                    if not m:
                        raise ValueError("JSON ölçümü eksik. train --source json çalıştırın.")
                    add("model_metrics",1,None,m["n_test"],rmspe=float(m["rmspe"]),mae=float(m["mae"]))
            del frame
    with engine.begin() as c:
        c.execute(text("DELETE FROM benchmark_results WHERE experiment<>'ingest_time'"))
        insert(c,"benchmark_results",records)
    print("Deney kayıtları",len(records))


def summary(c):
    raw = rows(c,"SELECT * FROM benchmark_results ORDER BY experiment,storage_type,repetition")
    groups = {}
    for r in raw:
        groups.setdefault((r["experiment"],r["storage_type"]),[]).append(r)
    result = []
    for (exp,source),series in groups.items():
        values = [float(r["duration_ms"]) for r in series if r["duration_ms"] is not None]
        result.append(dict(experiment=exp,storage_type=source,n=len(series),
            mean_ms=float(np.mean(values)) if values else None,
            median_ms=float(np.median(values)) if values else None,
            std_ms=float(np.std(values)) if values else None,
            extra=json.loads(series[0]["extra"])))
    return result
