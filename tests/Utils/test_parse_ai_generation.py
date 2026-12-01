from datetime import datetime

from tagoio_sdk.modules.Utils.parseAIGeneration import parseAIGeneration


def test_parse_ai_generation():
    """Test parseAIGeneration reads a generation job from a callback scope."""
    scopeItem = {
        "id": "job-1",
        "status": "completed",
        "created_at": "2026-11-04T12:00:00.000Z",
        "completed_at": "2026-11-04T12:00:02.000Z",
        "model": {"slug": "default", "effort": "auto"},
        "output": {"text": "{}", "json": {"severity": "high"}, "messages": []},
        "billing": {"mode": "free"},
    }

    job = parseAIGeneration(scopeItem)

    assert job["created_at"] == datetime(2026, 11, 4, 12, 0, 0)
    assert job["completed_at"] == datetime(2026, 11, 4, 12, 0, 2)
    assert job["output"]["json"]["severity"] == "high"
    assert scopeItem["created_at"] == "2026-11-04T12:00:00.000Z"


def test_parse_ai_generation_other_scope_items():
    """Test parseAIGeneration returns None for values that are not a generation job."""
    assert (
        parseAIGeneration({"id": "record-1", "variable": "temperature", "value": 21})
        is None
    )
    assert parseAIGeneration(None) is None
    assert parseAIGeneration({"id": "x", "status": "done", "billing": {}}) is None
    assert (
        parseAIGeneration({"id": "x", "status": "completed", "billing": None}) is None
    )
