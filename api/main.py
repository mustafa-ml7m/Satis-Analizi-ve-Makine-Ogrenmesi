import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from api.deps import DB, registry
from api.routers import benchmarks, forecasts, models, scenarios, stats, stores
from api.schemas import Health
from sales.db import make_engine


@asynccontextmanager
async def lifespan(app):
    app.state.engine = make_engine()
    try:
        with app.state.engine.connect() as conn:
            registry.refresh(conn)
    except SQLAlchemyError:
        logging.exception("Başlangıç bağlantısı kurulamadı")
    yield
    app.state.engine.dispose()


app = FastAPI(title="Rossmann · Satış tahmini",version="1.0",lifespan=lifespan)
for module in [stats,stores,forecasts,models,scenarios,benchmarks]:
    app.include_router(module.router)


@app.exception_handler(SQLAlchemyError)
def db_error(request:Request,exc:SQLAlchemyError):
    logging.exception("Veritabanı hatası")
    return JSONResponse(status_code=503,content={"detail":"MySQL sorgusu başarısız. API günlüğünü kontrol edin."})


@app.get("/health",response_model=Health,tags=["Sistem"])
def health(c:DB):
    rid,loaded,_,status = registry.refresh(c)
    tables = ["stores","daily_sales","planned_store_days","sales_docs","model_runs","cv_results",
              "backtest_predictions","forecasts","feature_importances","scenario_forecasts","benchmark_results"]
    counts = {table:c.scalar(text(f"SELECT COUNT(*) FROM {table}")) for table in tables}
    return dict(api="ok",db="ok",run_id=rid,loaded_run_id=loaded,model_status=status,table_counts=counts)
