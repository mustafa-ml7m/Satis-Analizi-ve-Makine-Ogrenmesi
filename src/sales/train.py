import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sqlalchemy import text

from .baseline import SeasonalNaive
from .config import CV, FUTURE, SEED, START, TEST
from .features import FEATURES, build_history_features, engineering, freeze, past, prep
from .loaders import load
from .metrics import coverage, interval, metrics, quantiles
from .repository import active, decode, insert, one
from .selection import CANDIDATES, HGB, NAIVE, RIDGE, select


def elapsed(start):
    return 1000*(perf_counter()-start)


def split(data, window):
    cutoff,start,end = window
    d = data.loc[data.sales_date<=pd.Timestamp(end)]
    train_mask = d.sales_date<=pd.Timestamp(cutoff)
    dates = d.loc[~train_mask,"sales_date"].drop_duplicates().sort_values()
    if not pd.DatetimeIndex(dates).equals(pd.date_range(start,end)):
        raise ValueError(f"Eksik dönem: {start} - {end}")
    enriched = build_history_features(d,cutoff,d)
    return enriched.loc[train_mask],enriched.loc[~train_mask]


def fit(i, history, cutoff):
    name,params = CANDIDATES[i]
    if name==NAIVE:
        return SeasonalNaive().fit(history,cutoff)
    estimator = (Ridge(**params,random_state=SEED) if name==RIDGE
                 else HistGradientBoostingRegressor(**params))
    model = Pipeline([("prep",prep(name==HGB)),("model",estimator)])
    return model.fit(history[FEATURES],np.log1p(history.sales))


def predict(model, frame):
    if isinstance(model,SeasonalNaive):
        return model.predict_levels(frame)
    return model.predict(frame[FEATURES]),np.full(len(frame),None,dtype=object)


def validate(engine, batch):
    raw,_ = load(engine,"relational",end=TEST[0])
    data = engineering(raw)
    scores = {i:[] for i in range(len(CANDIDATES))}
    errors = {i:[] for i in scores}
    records = []
    for fold, window in enumerate(CV,1):
        history,val = split(data,window)
        for i,(name,params) in enumerate(CANDIDATES):
            print(f"Doğrulama {fold}/3 · {name} {params}",flush=True)
            model = fit(i,history,window[0])
            pred,_ = predict(model,val)
            m = metrics(val.sales,np.expm1(pred).clip(min=0))
            scores[i].append(m["rmspe"])
            errors[i].append(np.log1p(val.sales.to_numpy())-pred)
            records.append(dict(batch_id=batch,algorithm=name,data_source="relational",
                params=json.dumps(params),fold_no=fold,train_end=window[0],val_start=window[1],
                val_end=window[2],n_val_dates=val.sales_date.nunique(),n_val_rows=len(val),
                rmspe=m["rmspe"],mae=m["mae"]))
    best,winner = select(scores)
    config = {i:(float(np.mean(scores[i])),float(np.std(scores[i])),quantiles(errors[i]))
              for i in best}
    return records,best,winner,config


def importance(model,name,test):
    if name==RIDGE:
        return dict(zip(model["prep"].get_feature_names_out(),np.abs(model["model"].coef_)))
    if name==HGB:
        sample = test.sample(min(len(test),50000),random_state=SEED)
        result = permutation_importance(model,sample[FEATURES],np.log1p(sample.sales),
                                        random_state=SEED,n_repeats=5,n_jobs=1)
        return dict(zip(FEATURES,result.importances_mean))
    return {}


def evaluate(engine,batch,source,choices,config,reference=None):
    raw,fetch_ms = load(engine,source)
    start = perf_counter()
    data = engineering(raw)
    history,test = split(data,TEST)
    preprocess_ms = elapsed(start)
    results = {}
    for i in choices:
        name,params = CANDIDATES[i]
        mean,std,q = config[i]
        print("Ayrılmış test",source,name,flush=True)
        start = perf_counter()
        model = fit(i,history,TEST[0])
        train_ms = elapsed(start)
        start = perf_counter()
        log_y,levels = predict(model,test)
        lo,p,hi = interval(log_y,q)
        predict_ms = elapsed(start)
        m = metrics(test.sales,p)
        if reference is None:
            reference = m["rmspe"]
        improvement = 100*(1-m["rmspe"]/reference) if reference else 0.
        record = dict(run_uuid=str(uuid4()),batch_id=batch,algorithm=name,data_source=source,
                      hyperparams=json.dumps(params),train_start=START,train_end=TEST[0],
                      test_start=TEST[1],test_end=TEST[2],n_train=len(history),n_test=len(test),
                      **m,cv_rmspe_mean=mean,cv_rmspe_std=std,residual_q10=q[0],residual_q90=q[1],
                      interval_coverage_test=coverage(test.sales,lo,hi),
                      baseline_improvement_pct=improvement,target_met=improvement>=10,
                      fetch_ms=fetch_ms,preprocess_ms=preprocess_ms,train_ms=train_ms,predict_ms=predict_ms)
        backtest = test[["store_id","sales_date","sales"]].rename(columns={"sales":"actual_sales"})
        backtest = backtest.assign(predicted_sales=p,abs_pct_error=np.abs(test.sales-p)/test.sales,
                                   fallback_level=levels)
        results[i] = (record,backtest,importance(model,name,test) if source=="relational" else {})
    return results,data


def save_runs(c,results):
    ids = {}
    for i,(record,bt,imp) in results.items():
        run = ids[i] = insert(c,"model_runs",[record])
        if record["data_source"]=="relational":
            insert(c,"backtest_predictions",bt.assign(run_id=run).to_dict("records"))
            insert(c,"feature_importances",(dict(run_id=run,feature_name=k,importance=float(v),rank_no=r)
                   for r,(k,v) in enumerate(sorted(imp.items(),key=lambda pair:-pair[1]),1)))
    return ids


def train(engine,source="both"):
    if source=="json":
        with engine.connect() as c:
            current = active(c)
            if not current:
                raise ValueError("Önce ilişkisel model eğitin.")
            batch = current["batch_id"]
            baseline = one(c,"""SELECT rmspe FROM model_runs WHERE batch_id=:b
                           AND data_source='relational' AND algorithm='seasonal_naive'""",b=batch)
        winner = CANDIDATES.index((current["algorithm"],decode(current["hyperparams"])))
        config = {winner:(float(current["cv_rmspe_mean"]),float(current["cv_rmspe_std"]),
                  (float(current["residual_q10"]),float(current["residual_q90"])))}
        results,_ = evaluate(engine,batch,"json",[winner],config,float(baseline["rmspe"]))
        with engine.begin() as c:
            save_runs(c,results)
        return
    batch = str(uuid4())
    cv,best,winner,config = validate(engine,batch)
    results,data = evaluate(engine,batch,"relational",best,config)
    cutoff = FUTURE[0]
    full = build_history_features(data,cutoff,data)
    bundle = dict(model=fit(winner,full,cutoff),cutoff=cutoff,stats=freeze(past(data,cutoff)),
                  q=config[winner][2],batch=batch)
    del data,full
    other = {}
    if source=="both":
        reference = results[0][0]["rmspe"]
        other,_ = evaluate(engine,batch,"json",[winner],config,reference)
    with engine.begin() as c:
        insert(c,"cv_results",cv)
        ids = save_runs(c,results)
        save_runs(c,other)
        run = ids[winner]
        path = Path("models")/f"run_{run}.joblib"
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".joblib.tmp")
        try:
            joblib.dump(bundle,tmp,compress=3)
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)
        c.execute(text("UPDATE model_runs SET is_active=0 WHERE is_active=1"))
        c.execute(text("UPDATE model_runs SET model_path=:path,is_active=1 WHERE run_id=:run"),
                  dict(path=path.as_posix(),run=run))
    print("Aktif model",run,flush=True)
