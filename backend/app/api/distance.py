"""An estimate of the distance between two localities, worked out on this computer."""

from fastapi import APIRouter
from pydantic import BaseModel

from ..utils.locality_distance import estimate

router = APIRouter()


class DistanceRequest(BaseModel):
    origin: str = ""
    destination: str = ""
    origin_id: int | None = None  # the locality chosen when a name fits more than one
    destination_id: int | None = None


@router.post("/distance-estimate")
def distance_estimate(body: DistanceRequest) -> dict:
    return estimate(body.origin, body.destination, body.origin_id, body.destination_id)
