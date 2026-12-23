from fastapi import APIRouter

from api.deps import DB
from api.schemas import Experiment
from sales.benchmark import summary

router = APIRouter(prefix="/benchmarks",tags=["Karşılaştırma"])


@router.get("/summary",response_model=list[Experiment])
def results(c:DB):
    return summary(c)
