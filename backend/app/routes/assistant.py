"""Availability of the optional structured ATLAS provider."""
from fastapi import APIRouter
from pydantic import BaseModel

from app.config import settings

router = APIRouter(prefix="/assistant", tags=["assistant"])


class AssistantCapabilities(BaseModel):
    structured_agent: bool


@router.get("/capabilities", response_model=AssistantCapabilities)
async def get_capabilities() -> AssistantCapabilities:
    return AssistantCapabilities(structured_agent=bool(settings.openai_api_key))
