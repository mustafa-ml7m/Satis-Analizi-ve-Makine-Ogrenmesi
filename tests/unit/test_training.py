import json
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

from sales import train
from sales.config import FUTURE, TEST
from sales.features import FEATURES, engineering
from sales.forecast import load_bundle, predict_days
from sales.ingest import calendar
from sales.selection import CANDIDATES, HGB, NAIVE, RIDGE


@pytest.fixture
def sample():
    df = pd.DataFrame(calendar()).rename(columns={"date_key":"sales_date"})
    df["sales_date"] = pd.to_datetime(df.sales_date)
    df = df[df.sales_date.between("2014-10-01","2015-07-31")].reset_index(drop=True)
    return df.assign(store_id=1, store_type="b", assortment="a", is_open=1,
                     competition_open_date=pd.Timestamp("2013-10-01"),
                     competition_distance_m=1234., has_promo2=0, promo2_start_date=pd.NaT,
                     promo_interval=None, holiday_type="0", school_holiday=0,
                     promo=df.index % 2, sales=1000+100*df.day_of_week+40*(df.index % 2))


def test_fit_and_publish(sample, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    # Keep the actual sklearn pipeline, using small trees only in this isolated test.
    grid = [(name, params | {"max_iter":3} if name==HGB else params)
            for name,params in CANDIDATES]
    monkeypatch.setattr(train, "CANDIDATES", grid)
    loads = []

    def load(engine, source, end=FUTURE[0]):
        loads.append((source,end))
        return sample.loc[sample.sales_date<=pd.Timestamp(end)].copy(), 1.0

    written = {}
    def record(c, table, records):
        rows = written.setdefault(table, [])
        rows.extend(records)
        return len(rows)

    monkeypatch.setattr(train, "load", load)
    monkeypatch.setattr(train, "insert", record)
    engine = MagicMock()
    train.train(engine)
    assert loads==[("relational", TEST[0]),("relational",FUTURE[0]),("json",FUTURE[0])]
    runs = written["model_runs"]
    assert len(written["cv_results"])==24 and len(runs)==4
    assert [r["algorithm"] for r in runs[:3]]==[NAIVE,RIDGE,HGB]
    assert all(r["n_test"]==48 for r in runs)
    assert len(written["backtest_predictions"])==3*48
    assert len(written["feature_importances"])>=len(FEATURES)
    assert not any(r["feature_name"]=="customers" for r in written["feature_importances"])
    selected = min(runs[:3], key=lambda m: (m["cv_rmspe_mean"],m["cv_rmspe_std"]))
    assert runs[-1]["algorithm"]==selected["algorithm"]
    assert runs[-1]["rmspe"]==pytest.approx(selected["rmspe"])
    rid = runs.index(selected)+1
    row = dict(selected,run_id=rid,model_path=f"models/run_{rid}.joblib")
    bundle = load_bundle(row)
    assert bundle["cutoff"]==FUTURE[0]
    with pytest.raises(ValueError):
        load_bundle(dict(row,batch_id="wrong"))
    plan = sample.tail(7).drop(columns=["sales"]).copy()
    plan["sales_date"] = pd.date_range(FUTURE[1],periods=7)
    plan.loc[plan.index[0],"is_open"] = 0
    pred = predict_days(bundle,plan)
    assert pred.iloc[0].upper_bound==0 and np.isfinite(pred.predicted_sales).all()
    json.dumps(pred.to_dict("records"),allow_nan=False)


def test_missing_date_and_held_out_sales(sample):
    data = engineering(sample)
    with pytest.raises(ValueError):
        train.split(data.iloc[:-1],TEST)
    history, val = train.split(data,TEST)
    data.loc[val.index, "sales"] *= 10
    again, changed = train.split(data,TEST)
    pd.testing.assert_frame_equal(history,again)
    pd.testing.assert_frame_equal(val[FEATURES],changed[FEATURES])
    assert history.sales_date.max()<val.sales_date.min()
