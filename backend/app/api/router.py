from fastapi import APIRouter, Depends

from app.api import alerts, availability, injuries, metrics, players, status, team, wellness
from app.core.security import require_access

router = APIRouter(dependencies=[Depends(require_access)])
for module in (players, metrics, wellness, availability, injuries, alerts, team, status):
    router.include_router(module.router)
