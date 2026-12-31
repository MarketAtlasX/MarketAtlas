from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.chatbot.llm.provider import MockLLM, reset_mock_fallback_flag
from app.chatbot.workflow.graph import run_chat
from app.config import settings


def test_followup_classification_without_system_prompt():
    try:
        assert MockLLM().generate("Classify: Query: What happened on the globe?")
    finally:
        reset_mock_fallback_flag()


@pytest.mark.asyncio
async def test_production_chat_searches_only_stored_headlines(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    row = SimpleNamespace(title="Canada announces new policy", event_date=datetime(2026, 1, 1),
                          source_url="https://example.org/report")
    session = MagicMock()
    result = MagicMock()
    result.all.return_value = [row]
    session.return_value.__aenter__.return_value.scalars = AsyncMock(return_value=result)
    with (
        patch("app.database.AsyncSessionLocal", session),
        patch("app.services.chat_history.persist_turn", new_callable=AsyncMock) as save,
        patch("app.chatbot.llm.provider.get_llm", return_value=MockLLM()),
    ):
        latest = await run_chat("What recent events are on the globe?", "one", "1")
        assert row.title in latest.response and latest.sources == [row.source_url]
        assert "AI analysis is unavailable" in latest.response
        missing = await run_chat("Japan", "one", "1")
        assert not missing.sources and row.title not in missing.response
        assert save.await_count == 4
