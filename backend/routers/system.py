"""System configuration and Mock/Live LLM mode switch endpoints."""

from fastapi import APIRouter, HTTPException

from backend.config import get_llm_mode, set_llm_mode, settings
from backend.schemas import SystemModeOut, SystemModeUpdate

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/mode", response_model=SystemModeOut)
def read_system_mode() -> SystemModeOut:
    return SystemModeOut(
        mode=get_llm_mode(),
        has_api_key=settings.has_valid_api_key,
        model=settings.llm_model,
        base_url=settings.llm_base_url,
    )


@router.post("/mode", response_model=SystemModeOut)
def update_system_mode(payload: SystemModeUpdate) -> SystemModeOut:
    try:
        new_mode = set_llm_mode(payload.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return SystemModeOut(
        mode=new_mode,
        has_api_key=settings.has_valid_api_key,
        model=settings.llm_model,
        base_url=settings.llm_base_url,
    )
