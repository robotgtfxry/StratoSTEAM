"""
Tryb radia sondy ustawiany w aplikacji (wykonuje stacja naziemna).
  POST /api/radio  {"profile": "zasieg" | "sredni" | "szybki"}
  GET  /api/radio  → {"profile": ...}
Faktyczny tryb sondy (z beaconu) jest w /api/mission, pole "radio".
"""
import json
import os
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from config import settings

router = APIRouter(prefix="/api/radio", tags=["radio"])
_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "radio.json")


def _verify_key(x_api_key: str = Header(...)):
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad API key")


class RadioIn(BaseModel):
    profile: Literal["zasieg", "sredni", "szybki"]


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def set_radio(body: RadioIn, _: None = Depends(_verify_key)):
    with open(_PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"profile": body.profile}, f)
    os.replace(_PATH + ".tmp", _PATH)
    return {"profile": body.profile}


@router.get("")
async def get_radio(_: None = Depends(_verify_key)):
    try:
        with open(_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"profile": None}
