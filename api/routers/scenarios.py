from fastapi import APIRouter, HTTPException, Query

from api.deps import DB, registry
from api.schemas import Request, Scenario, ScenarioRecord
from sales.forecast import scenario
from sales.repository import rows

router = APIRouter(prefix="/scenarios",tags=["Senaryolar"])


@router.post("",response_model=Scenario)
def create(c:DB,request:Request):
    _,run,bundle,_ = registry.refresh(c)
    if bundle is None:
        raise HTTPException(503,"Model hazır değil. Önce pipeline'ı çalıştırın.")
    try:
        return scenario(c,run,bundle,request)
    except LookupError as exc:
        raise HTTPException(404,str(exc)) from exc


@router.get("",response_model=list[ScenarioRecord])
def recent(c:DB,limit:int=Query(20,ge=1,le=100)):
    return rows(c,"""SELECT scenario_id,run_id,store_id,start_date,horizon_days,promo_policy,
        input_payload->>'$.plan_coverage' AS plan_coverage,total_predicted,created_at
        FROM scenario_forecasts ORDER BY scenario_id DESC LIMIT :n""",n=limit)
