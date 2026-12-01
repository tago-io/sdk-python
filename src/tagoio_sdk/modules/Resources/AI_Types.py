from datetime import datetime
from typing import Any
from typing import Literal
from typing import NotRequired
from typing import Optional
from typing import TypedDict
from typing import Union

from tagoio_sdk.common.Common_Type import GenericID


class AIGenerateUserMessage(TypedDict):
    type: Literal["user"]
    message: str
    files: NotRequired[list[str]]
    """
    Up to 5 TagoIO Files URLs from this profile, each up to 5 MB: images (.png, .jpg, .jpeg, .gif, .webp)
    or text (.txt, .csv, cut at 100 KB). A request attaches at most 5 files across all its messages,
    counting a file each time it appears. The Analysis needs a File / Access policy for each file,
    unless the file is public.
    """


class AIGenerateAssistantMessage(TypedDict):
    type: Literal["assistant"]
    message: str


AIGenerateMessage = Union[AIGenerateUserMessage, AIGenerateAssistantMessage]
"""A conversation turn, in the same shape the AI chat uses."""

AIGenerateEffort = Literal["auto", "none", "low", "medium", "high", "xhigh", "max"]
"""Thinking effort. A model that does not support the level rejects the request."""


class AIGenerateResponseFormat(TypedDict):
    type: Literal["json_schema"]
    name: str
    """
    Letters, digits, `_` and `-`, up to 64 characters.
    """
    schema: dict[str, Any]


class AIGenerateCallback(TypedDict):
    analysis: GenericID


class AIGenerateParams(TypedDict):
    messages: Union[list[AIGenerateMessage], str]
    """
    Conversation so far. The last message must be a `user` message. A string is sent as a single
    user message. Messages and `system` together are limited to about 16,000 tokens.
    """
    system: NotRequired[str]
    """
    System instructions for the model.
    """
    model: NotRequired[str]
    """
    Catalog model to run. When omitted, the profile's chat model is used, then the free default model.
    """
    effort: NotRequired[AIGenerateEffort]
    """
    Thinking effort. When omitted, the API resolves it for the model.
    """
    custom: NotRequired[bool]
    """
    Marks `model` as a custom wire id for the profile's own provider key, not a catalog slug.
    """
    response_format: NotRequired[AIGenerateResponseFormat]
    """
    Ask for JSON output that follows a JSON schema (max 32 KB). The parsed object is returned in
    `output.json`. The API does not check it against the schema, so validate it before use.
    """
    max_output_tokens: NotRequired[int]
    """
    Maximum output tokens, a positive integer up to 18,000. When omitted, the AI chat default applies.
    """
    image_detail: NotRequired[Literal["low", "high", "original", "auto"]]
    """
    Detail level for every image attached to the request (default: "high").
    Only OpenAI-family models read it; other providers ignore it.
    """
    wait: NotRequired[float]
    """
    Seconds to wait for the result before the API answers with a pending job (default: 10).
    Values above 25 wait 25. Must not be negative. Use 0 to return right away.
    """
    callback: NotRequired[AIGenerateCallback]
    """
    Analysis to run when the job reaches a final status, with the job as `scope[0]`. The Analysis token
    must hold `run_analysis` on it, or the request is rejected before the job starts.

    If the API process running the job stops (for example, during a deploy), the job reads as `failed`
    with `interrupted` and the callback does not run. Keep a fallback, such as reading the job with
    `getGeneration`, when the result matters.
    """


class AIGenerateOptions(TypedDict, total=False):
    idempotencyKey: str
    """
    Key that makes the request safe to retry: a repeated key returns the existing job instead of
    starting a new one, even if the body differs. Letters, digits, `_` and `-`, up to 64 characters.
    Kept for 1 hour. When omitted, the SDK generates one per call so its own retries never start
    a second generation.
    """


class AIGenerateAndWaitOptions(AIGenerateOptions, total=False):
    timeout: float
    """
    Seconds to wait for the generation to finish (default: 25, which leaves room inside the default
    30 s Analysis timeout). At the timeout, the job is returned as it is, possibly still `queued` or
    `in_progress`. 0 checks once without waiting. Must be finite.
    """


AIGenerationStatus = Literal[
    "queued", "in_progress", "completed", "incomplete", "failed"
]

AIGenerationErrorCode = Literal[
    "provider_error", "model_unavailable", "interrupted", "timeout"
]


class AIGenerationModel(TypedDict):
    slug: str
    """
    Catalog slug, or `custom:<id>` for a custom model on the profile's own provider key.
    """
    effort: str
    """
    Resolved thinking effort.
    """


class AIGenerationOutput(TypedDict):
    text: str
    json: NotRequired[Any]
    """
    Present on `completed` jobs that gave `response_format`: the parsed object, or None when the model
    did not return valid JSON. Neither the API nor the SDK checks it against the schema.
    """
    messages: list[AIGenerateAssistantMessage]
    """
    Assistant turns, ready to append to your `messages` history.
    """


class AIGenerationIncompleteDetails(TypedDict):
    reason: Literal["max_output_tokens", "content_filter"]


class AIGenerationError(TypedDict):
    code: AIGenerationErrorCode
    message: str


class AIGenerationBilling(TypedDict):
    mode: Literal["free", "wallet", "byok"]
    charged: NotRequired[str]
    """
    Amount charged, as a decimal string, on a finished wallet job that was charged.
    """
    currency: NotRequired[str]


class AIGenerationCallback(TypedDict):
    analysis: GenericID
    status: Literal["pending", "sent", "failed"]


class AIGeneration(TypedDict):
    id: GenericID
    """
    Job ID, for `getGeneration`.
    """
    status: AIGenerationStatus
    """
    `queued` or `in_progress` while running; `completed`, `incomplete` or `failed` once finished.
    """
    created_at: datetime
    completed_at: NotRequired[datetime]
    """
    Set when the job finishes. Absent while it runs and on jobs that read as `interrupted`.
    """
    model: Optional[AIGenerationModel]
    """
    Present from the start. None only when the model could not be resolved (`model_unavailable`).
    """
    output: NotRequired[AIGenerationOutput]
    incomplete_details: NotRequired[AIGenerationIncompleteDetails]
    error: NotRequired[AIGenerationError]
    billing: AIGenerationBilling
    """
    How the generation is billed. Token counts are never returned.
    """
    callback: NotRequired[AIGenerationCallback]
    """
    The callback requested with the job. Inside the callback Analysis it still reads `pending`:
    the API records `sent` or `failed` after the run.
    """
