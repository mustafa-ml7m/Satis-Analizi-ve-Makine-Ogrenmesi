"""Run the acceptance checks in order and resume from the database."""
import json
import subprocess
import sys
from pathlib import Path

import requests
from sqlalchemy import text

from .benchmark import summary
from .db import make_engine
from .forecast import load_bundle
from .repository import active, one, rows

OUT = Path("results")
URL = "http://api:8000"


def run(*args):
    print("\n>>>", *args, flush=True)
    subprocess.run(args, check=True)


def cli(*args):
    run(sys.executable, "-m", "sales.cli", *args)


def snapshot(engine):
    with engine.connect() as c:
        model = active(c)
        if not model:
            raise RuntimeError("Aktif model bulunamadı.")
        batch = model["batch_id"]
        data = {
            "database": one(c, "SELECT DATABASE() AS db, VERSION() AS version"),
            "tables": rows(c, "SHOW FULL TABLES"),
            "history": one(c, """SELECT COUNT(*) AS n, COUNT(DISTINCT store_id) AS stores,
                 SUM(is_open AND sales>0) AS eligible, MIN(sales_date) AS first_day,
                 MAX(sales_date) AS last_day FROM daily_sales"""),
            "models": rows(c, "SELECT * FROM model_runs WHERE batch_id=:b ORDER BY run_id", b=batch),
            "cv": rows(c, "SELECT * FROM cv_results WHERE batch_id=:b ORDER BY id", b=batch),
            "importance": rows(c, """SELECT f.* FROM feature_importances f JOIN model_runs m
                USING(run_id) WHERE batch_id=:b ORDER BY run_id, rank_no""", b=batch),
            "backtest": rows(c, """SELECT sales_date, SUM(actual_sales) AS actual,
                SUM(predicted_sales) AS predicted FROM backtest_predictions
                WHERE run_id=:rid GROUP BY sales_date ORDER BY sales_date""", rid=model["run_id"]),
            "fallback": rows(c, """SELECT fallback_level, COUNT(*) AS n FROM backtest_predictions b
                JOIN model_runs m USING(run_id) WHERE m.batch_id=:b
                AND m.algorithm='seasonal_naive' GROUP BY fallback_level""", b=batch),
            "forecast": one(c, """SELECT COUNT(*) AS n, COUNT(DISTINCT store_id) AS stores,
                COUNT(DISTINCT forecast_date) AS days, SUM(NOT is_open) AS closed,
                SUM(predicted_sales) AS total, SUM(lower_bound>predicted_sales OR
                upper_bound<predicted_sales OR (NOT is_open AND upper_bound<>0)) AS invalid
                FROM v_active_forecasts"""),
            "benchmark": summary(c),
        }
    for key, path in [("health","/health"),("comparison","/forecasts/summary")]:
        response = requests.get(URL+path, timeout=120)
        response.raise_for_status()
        data[key] = response.json()
    data["comparison"].pop("store_summaries")
    print(data["health"], data["forecast"], flush=True)
    for row in data["models"]:
        print(row["algorithm"],row["data_source"],"RMSPE",row["rmspe"],"MAE",row["mae"])
    tmp = OUT / "measurements.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, default=str, indent=2), encoding="utf8")
    tmp.replace(OUT / "measurements.json")


def main():
    OUT.mkdir(exist_ok=True)
    engine = make_engine()
    with engine.connect() as c:
        tables = rows(c,"SHOW FULL TABLES")
        print("MySQL", c.scalar(text("SELECT VERSION()")), tables, flush=True)
        if len(tables)<20:
            raise RuntimeError("Eksik MySQL şeması.")
        fresh = not c.scalar(text("SELECT EXISTS(SELECT 1 FROM daily_sales)"))
    run("ruff", "check", "src", "api", "ui", "tests")
    run("pytest", "-q", "-m", "not integration", "--cov=sales", "--cov=api", "--cov-report=")
    cli("ingest")
    if fresh:
        cli("ingest")
    run("pytest", "-v", "tests/integration", "-k", "test_db or test_equal", "--cov=sales",
        "--cov=api", "--cov-append", "--cov-report=")
    with engine.connect() as c:
        model = active(c)
        if model:
            load_bundle(model)
            json_run = c.scalar(text("""SELECT COUNT(*) FROM model_runs WHERE batch_id=:b
                AND data_source='json'"""), {"b":model["batch_id"]})
    if not model:
        cli("train", "--source", "both")
    elif not json_run:
        cli("train", "--source", "json")
    else:
        print("Eğitim zaten tamamlanmış. Sürüm",model["run_id"])
    with engine.connect() as c:
        need_forecast = c.scalar(text("SELECT COUNT(*) FROM v_active_forecasts")) != 41088
        measured = c.scalar(text("""SELECT COUNT(DISTINCT experiment,storage_type)
            FROM benchmark_results WHERE created_at >= (SELECT created_at FROM model_runs
            WHERE is_active=1) AND experiment<>'ingest_time'"""))
    if need_forecast:
        cli("forecast")
        cli("forecast")
    cli("smoke", "--api-url", URL)
    snapshot(engine)
    if measured != 15:
        cli("benchmark", "--repeats", "10")
    snapshot(engine)
    run("pytest", "-v", "tests/integration", "-k", "not (test_db or test_equal)",
        "--cov=sales", "--cov=api", "--cov-append", "--cov-report=term-missing",
        "--cov-report=json:results/coverage.json", "--cov-fail-under=70")
    print("Tüm aşamalar tamamlandı.", flush=True)


if __name__ == "__main__":
    main()
