import math
import time
import uuid

from typing import Optional

from tagoio_sdk.common.Common_Type import GenericID
from tagoio_sdk.common.tagoio_module import TagoIOModule
from tagoio_sdk.infrastructure.api_request import TagoIORequestError
from tagoio_sdk.infrastructure.api_request import isTransportError
from tagoio_sdk.modules.Resources.AI_Types import AIGenerateAndWaitOptions
from tagoio_sdk.modules.Resources.AI_Types import AIGenerateOptions
from tagoio_sdk.modules.Resources.AI_Types import AIGenerateParams
from tagoio_sdk.modules.Resources.AI_Types import AIGeneration
from tagoio_sdk.modules.Utils.dateParser import dateParser


# ? The API holds a single request at most this long, which also leaves
# ? room inside the default 30 s Analysis timeout.
MAX_WAIT_SECONDS = 25
# ? Allowance on top of the time left, for the API to answer once its wait ends.
REQUEST_GRACE_SECONDS = 3
# ? First pause before generateAndWait re-sends a request that failed in
# ? transit; it doubles on each failure, up to the poll interval.
RETRY_DELAY_SECONDS = 1
# ? Pause between generateAndWait reads of a running job: the API's `Retry-After`.
POLL_INTERVAL_SECONDS = 5

FINAL_STATUSES = ("completed", "incomplete", "failed")
DATE_FIELDS = ["created_at", "completed_at"]


def secondsLeft(deadline: float) -> float:
    return max(deadline - time.monotonic(), 0)


def waitTimeout(options: AIGenerateAndWaitOptions) -> float:
    timeout = options.get("timeout")
    if timeout is None:
        return MAX_WAIT_SECONDS
    if not math.isfinite(timeout) or timeout < 0:
        raise ValueError(
            "generateAndWait timeout must be a finite number of seconds, 0 or more"
        )
    return timeout


class AI(TagoIOModule):
    def generate(
        self, params: AIGenerateParams, options: Optional[AIGenerateOptions] = None
    ) -> AIGeneration:
        """
        @description:
            Generates a response with the profile's AI. Pure completion: no chat history and no
            TagoIO tools. Requires an Analysis token.

            The API waits up to `wait` seconds (default 10, max 25). If the generation finishes in
            time, the returned job has a final status (`completed`, `incomplete` or `failed`).
            Otherwise it is still `queued` or `in_progress`. Use `generateAndWait` to wait for the
            finished job, or set `callback` to run an Analysis when it finishes.

            Raises `TagoIORequestError` with the API's message when the profile already runs
            3 generations or used up its free monthly AI requests (429), when the AI Wallet has
            no funds (402), or when the body is invalid (400).

            The SDK sends the request again only when it could not connect to the API. After any
            other failure, such as a timeout, call again with the same `idempotencyKey`: the API
            returns the existing job instead of starting a second generation.

        @example:
            If receive an error "Authorization Denied", check policy **AI** / **Access** for the Analysis in Access Management.
            ```python
            # Let another Analysis handle the result, with the job as its scope
            resources = Resources()
            resources.ai.generate({
                "messages": "Write the weekly report for these readings: ...",
                "wait": 0,
                "callback": {"analysis": "report-handler-analysis-id"},
            })
            ```
        """
        idempotencyKey = (options or {}).get("idempotencyKey") or uuid.uuid4().hex
        return self._postGenerate(params, idempotencyKey)

    def generateAndWait(
        self,
        params: AIGenerateParams,
        options: Optional[AIGenerateAndWaitOptions] = None,
    ) -> AIGeneration:
        """
        @description:
            Generates a response and waits up to `timeout` seconds (default 25) for the generation
            to finish. Requires an Analysis token. This method sets `wait` itself, so a `wait` in
            `params` is ignored.

            Returns the job once its status is `completed`, `incomplete` or `failed`. If it is still
            `queued` or `in_progress` at the timeout, returns the job as last read: the generation
            keeps running on the API, and `getGeneration` reads it later by `job["id"]`.

            Each request is limited to the time left plus a few seconds. Requests that get no
            response or a 5xx are retried only while time remains, always with the same idempotency
            key, so a retry never starts a second generation. If they still fail at the timeout,
            the call raises `TagoIORequestError` only when no job was started. API rejections (4xx)
            are not retried; see `generate`. For generations that may take longer than the Analysis
            can run, use `generate` with `callback`.

        @example:
            If receive an error "Authorization Denied", check policy **AI** / **Access** for the Analysis in Access Management.
            ```python
            resources = Resources()
            job = resources.ai.generateAndWait({
                "system": "You summarize sensor readings in one sentence.",
                "messages": "Readings from the last hour: 21.5C, 22.1C, 23.8C",
            })
            if job["status"] in ("queued", "in_progress"):
                print(f"Still running, check later: {job['id']}")
            else:
                print(job["status"], job.get("output", {}).get("text"))
            ```

            Structured output:
            ```python
            resources = Resources()
            job = resources.ai.generateAndWait({
                "messages": "Classify: pump vibration at 12 mm/s",
                "response_format": {
                    "type": "json_schema",
                    "name": "alert",
                    "schema": {
                        "type": "object",
                        "properties": {"severity": {"type": "string", "enum": ["low", "high"]}},
                        "required": ["severity"],
                    },
                },
            })
            # `json` is None when the model did not return JSON. The API does not
            # check it against the schema, so validate it before use.
            result = job.get("output", {}).get("json") or {}
            if result.get("severity") in ("low", "high"):
                print(result["severity"])
            ```
        """
        options = options or {}
        deadline = time.monotonic() + waitTimeout(options)
        idempotencyKey = options.get("idempotencyKey") or uuid.uuid4().hex

        job = None
        retryDelay = RETRY_DELAY_SECONDS
        while True:
            try:
                job = self._requestBeforeDeadline(params, idempotencyKey, job, deadline)
                retryDelay = RETRY_DELAY_SECONDS
            except TagoIORequestError as error:
                if not isTransportError(error):
                    raise
                if secondsLeft(deadline) == 0:
                    # ? Out of time. A job that already started is returned as last
                    # ? read, so the caller keeps its id; with no job, the error is all there is.
                    if job is None:
                        raise
                    return job
                time.sleep(min(retryDelay, secondsLeft(deadline)))
                retryDelay = min(retryDelay * 2, POLL_INTERVAL_SECONDS)
                continue

            if job["status"] in FINAL_STATUSES or secondsLeft(deadline) == 0:
                return job
            # ? GET answers at once, so pause between reads. The last pause ends at
            # ? the deadline, and the read after it returns the job as it stands.
            time.sleep(min(POLL_INTERVAL_SECONDS, secondsLeft(deadline)))

    def getGeneration(self, generationID: GenericID) -> AIGeneration:
        """
        @description:
            Gets a generation job started by `generate`, as it stands. The API answers right away;
            it does not wait for the job to finish. Jobs are kept for 1 hour; a missing, expired,
            or other profile's job is rejected (404). Requires an Analysis token.

        @example:
            If receive an error "Authorization Denied", check policy **AI** / **Access** for the Analysis in Access Management.
            ```python
            resources = Resources()
            job = resources.ai.getGeneration("generation-id")
            print(job["status"], job.get("output", {}).get("text"))
            ```
        """
        return self._fetchGeneration(generationID)

    def _requestBeforeDeadline(
        self,
        params: AIGenerateParams,
        idempotencyKey: str,
        job: Optional[AIGeneration],
        deadline: float,
    ) -> AIGeneration:
        """Starts the job, or reads it once started, in a single attempt."""
        waitLimit = min(secondsLeft(deadline), MAX_WAIT_SECONDS)
        # ? One attempt per request: generateAndWait owns the retries, so it can
        # ? stop at the deadline instead of waiting through the SDK-wide retries.
        # ? The request timeout keeps a stalled connection from long outliving the deadline.
        requestConfig = {"attempts": 1, "timeout": waitLimit + REQUEST_GRACE_SECONDS}
        if job is not None:
            return self._fetchGeneration(job["id"], requestConfig)

        # ? Rounded to 0.1 s. Rounding down would send 24.9 for a 25 s timeout, as
        # ? the clock always moves before this line, and add a read at the deadline.
        wait = round(waitLimit, 1)
        return self._postGenerate(
            {**params, "wait": wait}, idempotencyKey, requestConfig
        )

    def _postGenerate(
        self,
        params: AIGenerateParams,
        idempotencyKey: str,
        requestConfig: Optional[dict] = None,
    ) -> AIGeneration:
        messages = params["messages"]
        if isinstance(messages, str):
            messages = [{"type": "user", "message": messages}]

        result = self.doRequest(
            {
                "path": "/ai/generate",
                "method": "POST",
                "body": {
                    **params,
                    "messages": messages,
                    "idempotency_key": idempotencyKey,
                },
                **(requestConfig or {}),
            }
        )

        return dateParser(result, DATE_FIELDS)

    def _fetchGeneration(
        self, generationID: GenericID, requestConfig: Optional[dict] = None
    ) -> AIGeneration:
        result = self.doRequest(
            {
                "path": f"/ai/generate/{generationID}",
                "method": "GET",
                **(requestConfig or {}),
            }
        )

        return dateParser(result, DATE_FIELDS)
