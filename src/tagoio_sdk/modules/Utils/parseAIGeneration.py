from typing import Any
from typing import Optional

from tagoio_sdk.modules.Resources.AI_Types import AIGeneration
from tagoio_sdk.modules.Utils.dateParser import dateParser


STATUSES = ("queued", "in_progress", "completed", "incomplete", "failed")


def parseAIGeneration(value: Any) -> Optional[AIGeneration]:
    """
    Reads an AI generation job from a callback Analysis scope.

    When a job started with `callback` reaches a final status, the API runs the
    callback Analysis with the job as `scope[0]`. If the API process running the
    job stops, the callback does not run. Returns the job with its dates parsed,
    or None when the value is not a generation job, for example when the
    Analysis also runs from other triggers.

    Example:
        ```python
        from tagoio_sdk import Analysis
        from tagoio_sdk.modules.Utils.parseAIGeneration import parseAIGeneration


        def handle_report(context, scope: list) -> None:
            job = parseAIGeneration(scope[0]) if scope else None
            if job and job["status"] == "completed":
                print(job["output"]["text"])


        Analysis.use(handle_report)
        ```
    """
    if not isinstance(value, dict):
        return None

    isJob = (
        isinstance(value.get("id"), str)
        and value.get("status") in STATUSES
        and isinstance(value.get("billing"), dict)
    )
    if not isJob:
        return None

    return dateParser({**value}, ["created_at", "completed_at"])
