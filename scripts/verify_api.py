"""Exercise the live REST API, including persisted scenarios and plan coverage."""
import json
import os
from datetime import date
from math import isclose
from urllib.error import HTTPError
from urllib.request import Request, urlopen

base = os.getenv("TEST_API", "http://127.0.0.1:8000")
passed = set()
count = 0


def visit(path, body=None, expected=200):
    global count
    request = Request(base+path, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type":"application/json"})
    try:
        with urlopen(request,timeout=100) as answer:
            assert answer.status==expected
            result = json.load(answer)
    except HTTPError as exc:
        if exc.code!=expected:
            raise AssertionError((path,exc.code,exc.read()[:250])) from exc
        result = None
    count += 1
    if expected==200:
        passed.add((request.method if hasattr(request,"method") else request.get_method(),
                    path.split("?")[0]))
    return result


def verify():
    spec=visit("/openapi.json")
    h=visit("/health")
    assert h["db"]=="ok" and h["model_status"]=="ready"
    assert h["run_id"]==h["loaded_run_id"]
    models=visit("/models")
    m=visit("/models/active")
    assert m["run_id"]==h["run_id"] and sum(r["is_active"] for r in models)==1
    twin=next(r for r in models if r["batch_id"]==m["batch_id"] and r["data_source"]=="json")
    for key in ("algorithm","hyperparams","rmspe","rmse","mape","mae","r2","wape","n_test"):
        assert twin[key]==m[key],key
    cv=visit("/models/cv-results")
    assert len(cv)==24 and all(r["n_val_dates"]==48 for r in cv)
    path="/models/"+str(m["run_id"])
    assert len(visit(path+"/backtest"))==48
    assert visit(path+"/backtest?granularity=week&store_id=1")
    assert len(visit(path+"/feature-importances?top=15"))==15
    for dim,n in (("store_type",4),("day_of_week",7)):
        assert len(visit(path+"/error-breakdown?dimension="+dim))==n
    assert len(visit("/benchmarks/summary"))==17
    print("Model, JSON, test, önem, 17 deney grubu OK",flush=True)
    summary=visit("/forecasts/summary")
    stores=visit("/stores?limit=1115")
    assert len(stores)==1115 and len(summary["store_summaries"])==856
    missing=min({s["store_id"] for s in stores}-{s["store_id"] for s in summary["store_summaries"]})
    assert visit("/stores/1")["store_id"]==1
    subset=visit("/stores?store_type=a&assortment=a&limit=8&offset=3")
    assert len(subset)==8 and all(r["store_type"]==r["assortment"]=="a" for r in subset)
    assert len(visit("/stores/1/history?start=2015-07-01&end=2015-07-31"))==31
    visit("/stores/60000",expected=404)
    assert summary["n_stores_compared"]+summary["excluded_stores"]==856
    assert all((date.fromisoformat(y)-date.fromisoformat(x)).days==47
               for x,y in summary["comparison_period"].values())
    total=0
    for t in "abcd":
        s=visit("/forecasts/summary?store_type="+t)
        assert s["n_days"]==48 and all(r["store_type"]==t for r in s["store_summaries"])
        total+=s["total"]
    assert isclose(total,summary["total"],abs_tol=.01)
    for period in ("day","week"):
        forecast=visit("/forecasts?granularity="+period)["points"]
        assert isclose(sum(r["total_sales"] for r in forecast),total,abs_tol=.01)
        assert all(r["lower_bound"]<=r["total_sales"]<=r["upper_bound"] for r in forecast)
    assert visit(f"/forecasts?store_id={missing}")["coverage_warning"]
    plan=visit("/forecasts?store_id=1")["points"]
    assert len(plan)==48
    print("Mağaza kapsamı, filtreler, tahminler OK",flush=True)
    time="start=2015-07-01&end=2015-07-31&store_type=a"
    k=visit("/stats/overview?"+time)
    for g in ("day","week","month"):
        obs=visit("/stats/timeseries?granularity="+g+"&"+time)
        assert sum(row["total_sales"] for row in obs)==k["total_sales"]
    assert visit("/stats/timeseries?scope=forecast_stores&"+time)
    for dim in ("store_type","assortment","day_of_week","month","year_month","promo","holiday"):
        rows=visit("/stats/breakdown?dimension="+dim+"&"+time)
        assert sum(r["total_sales"] for r in rows)==k["total_sales"]
    visit("/stats/overview?start=2015-07-03&end=2015-06-01",expected=422)
    print("Tarih ve dönem filtreleri, yedi kırılım OK",flush=True)
    body=dict(store_id=missing,start_date="2015-08-01",horizon_days=7,promo_policy="plan")
    visit("/scenarios",body|{"horizon_days":49},422)
    visit("/scenarios",body|{"store_id":60000},404)
    result=visit("/scenarios",body)
    assert result["plan_coverage"]=="none" and result["assumptions"]
    assert len(result["days"])==7
    recent=visit("/scenarios?limit=100")
    assert any(r["scenario_id"]==result["scenario_id"] for r in recent)
    assert {"none","full","partial"} <= {r["plan_coverage"] for r in recent}
    expected={(method.upper(),route.replace("{run_id}",str(m["run_id"])).replace("{store_id}","1"))
              for route,item in spec["paths"].items() for method in item}
    assert len(expected)==18 and not expected-passed, expected-passed
    print(f"Canlı REST kontrolü başarılı. {len(expected)}/18 işlem, {count} HTTP isteği. "
          f"Plansız mağaza {missing}, senaryo {result['scenario_id']}.")


if __name__=="__main__":
    verify()
