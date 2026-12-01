import re

from datetime import datetime

import pytest
import requests
import urllib3

from requests_mock.mocker import Mocker

from tagoio_sdk.infrastructure.api_request import TagoIORequestError
from tagoio_sdk.modules.Resources import AI as ai_module
from tagoio_sdk.modules.Resources.Resources import Resources


POST_URL = "https://api.tago.io/ai/generate"
GET_URL = "https://api.tago.io/ai/generate/job-1"
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
CLOCK_TICK = 0.001


def mockJob() -> dict:
    return {
        "id": "job-1",
        "status": "completed",
        "created_at": "2026-11-04T12:00:00.000Z",
        "completed_at": "2026-11-04T12:00:02.000Z",
        "model": {"slug": "default", "effort": "auto"},
        "output": {"text": "hi", "messages": [{"type": "assistant", "message": "hi"}]},
        "billing": {"mode": "wallet", "charged": "0.0042", "currency": "USD"},
    }


def mockPendingJob(status: str = "in_progress") -> dict:
    return {
        "id": "job-1",
        "status": status,
        "created_at": "2026-11-04T12:00:00.000Z",
        "model": {"slug": "default", "effort": "auto"},
        "billing": {"mode": "wallet"},
    }


def ok(result: dict) -> dict:
    return {"status": True, "result": result}


def apiError(message: str) -> dict:
    return {"status": False, "message": message}


def networkError() -> requests.exceptions.ConnectionError:
    """A connection lost after the request was sent."""
    return requests.exceptions.ConnectionError("Connection aborted.")


def connectionRefused() -> requests.exceptions.ConnectionError:
    """The error requests raises when it cannot connect."""
    return requests.exceptions.ConnectionError(
        urllib3.exceptions.MaxRetryError(None, "/ai/generate", "connection refused")
    )


def ai() -> ai_module.AI:
    return Resources({"token": "your_token_value"}).ai


def near(seconds):
    """Matches durations measured on the fake clock, which moves a little on every reading."""
    return pytest.approx(seconds, abs=0.05)


class FakeClock:
    """A clock that sleep advances instead of waiting. Like a real one, it moves on every reading."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps = []

    def monotonic(self) -> float:
        self.now += CLOCK_TICK
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def respondAfter(self, seconds: float, result: dict):
        """A response that takes that long to arrive, as when the API holds the request."""

        def respond(_request, _context) -> dict:
            self.now += seconds
            return result

        return respond


@pytest.fixture
def clock(monkeypatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(ai_module, "time", fake)
    return fake


def testAIMethodGenerate(requests_mock: Mocker) -> None:
    """Test generate posts the params with a generated idempotency key and parses the dates."""
    requests_mock.post(POST_URL, json=ok(mockJob()))
    params = {"messages": [{"type": "user", "message": "hello"}], "wait": 0}

    result = ai().generate(params)

    body = requests_mock.last_request.json()
    assert KEY_PATTERN.match(body.pop("idempotency_key"))
    assert body == params
    assert isinstance(result["created_at"], datetime)
    assert isinstance(result["completed_at"], datetime)


def testAIMethodGenerateStringMessage(requests_mock: Mocker) -> None:
    """Test generate sends a string as a single user message."""
    requests_mock.post(POST_URL, json=ok(mockJob()))

    ai().generate({"messages": "hello"})

    assert requests_mock.last_request.json()["messages"] == [
        {"type": "user", "message": "hello"}
    ]


@pytest.mark.parametrize("idempotencyKey", ["my-key", None])
def testAIMethodGenerateKeepsKeyAcrossRetries(
    requests_mock: Mocker, monkeypatch, idempotencyKey
) -> None:
    """Test generate re-sends a request that could not connect with the same key."""
    monkeypatch.setattr("time.sleep", lambda _: None)
    requests_mock.post(
        POST_URL, [{"exc": connectionRefused()}, {"json": ok(mockJob())}]
    )

    ai().generate({"messages": "hello"}, {"idempotencyKey": idempotencyKey})

    keys = [
        request.json()["idempotency_key"] for request in requests_mock.request_history
    ]
    assert len(keys) == 2
    assert keys[0] == keys[1]
    if idempotencyKey:
        assert keys[0] == idempotencyKey
    else:
        assert KEY_PATTERN.match(keys[0])


def testAIMethodGenerateRejectionNotRetried(requests_mock: Mocker) -> None:
    """Test generate raises the API message on a 4xx, without retrying."""
    message = "Too many AI generations running for this profile (max 3)"
    requests_mock.post(POST_URL, status_code=429, json=apiError(message))

    with pytest.raises(TagoIORequestError) as raised:
        ai().generate({"messages": "hello"})

    assert raised.value.message == message
    assert raised.value.status == 429
    assert requests_mock.call_count == 1


def testAIMethodGenerateServerErrorNotRetried(requests_mock: Mocker) -> None:
    """Test generate makes a single attempt when the API answers 5xx."""
    requests_mock.post(POST_URL, status_code=503, json=apiError("Service Unavailable"))

    with pytest.raises(TagoIORequestError) as raised:
        ai().generate({"messages": "hello"})

    assert raised.value.status == 503
    assert requests_mock.call_count == 1


def testAIMethodGetGeneration(requests_mock: Mocker) -> None:
    """Test getGeneration reads the job and parses its dates."""
    requests_mock.get(GET_URL, json=ok(mockJob()))

    result = ai().getGeneration("job-1")

    assert result["status"] == "completed"
    assert isinstance(result["created_at"], datetime)
    assert isinstance(result["completed_at"], datetime)


def testAIMethodGetGenerationMissingJob(requests_mock: Mocker) -> None:
    """Test getGeneration raises the API message for a missing job."""
    requests_mock.get(
        GET_URL, status_code=404, json=apiError("AI generation not found")
    )

    with pytest.raises(TagoIORequestError, match="AI generation not found"):
        ai().getGeneration("job-1")


def testAIMethodGenerateAndWaitPollsUntilFinished(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait waits on the POST, then polls every 5 s until the job finishes."""
    post = requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )
    get = requests_mock.get(
        GET_URL,
        [
            {"json": ok(mockPendingJob())},
            {"json": ok(mockPendingJob())},
            {"json": ok(mockJob())},
        ],
    )

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 60})

    assert post.last_request.json()["wait"] == 25
    assert clock.sleeps == [5, 5, 5]
    assert get.call_count == 3
    assert result["status"] == "completed"


def testAIMethodGenerateAndWaitReturnsRunningJobAtTimeout(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait returns the running job at the timeout, after a last read at the deadline."""
    requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )
    get = requests_mock.get(GET_URL, json=ok(mockPendingJob()))

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 32})

    assert clock.sleeps == near([5, 2])
    assert get.call_count == 2
    assert result["status"] == "in_progress"


def testAIMethodGenerateAndWaitReturnsJobWhenLastReadFails(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait returns the job it has when the reads still fail at the timeout."""
    requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )
    get = requests_mock.get(GET_URL, status_code=503)

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 32})

    assert result["id"] == "job-1"
    assert result["status"] == "in_progress"
    assert get.call_count == 3
    assert clock.sleeps == near([5, 1, 1])


def testAIMethodGenerateAndWaitRoundsWaitToTimeout(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait cuts the POST wait to the timeout, rounded to 0.1 s."""
    requests_mock.post(POST_URL, json=ok(mockJob()))

    ai().generateAndWait({"messages": "hello"}, {"timeout": 7.33})

    assert requests_mock.last_request.json()["wait"] == 7.3


def testAIMethodGenerateAndWaitDefaultTimeout(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait by default sends one POST with wait 25 and does not poll."""
    requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )

    result = ai().generateAndWait({"messages": "hello"})

    assert requests_mock.last_request.json()["wait"] == 25
    assert requests_mock.call_count == 1
    assert clock.sleeps == []
    assert result["status"] == "in_progress"


def testAIMethodGenerateAndWaitZeroTimeout(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait with timeout 0 sends one POST with wait 0 and does not poll."""
    requests_mock.post(POST_URL, status_code=202, json=ok(mockPendingJob()))

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 0})

    assert requests_mock.last_request.json()["wait"] == 0
    assert requests_mock.call_count == 1
    assert clock.sleeps == []
    assert result["status"] == "in_progress"


def testAIMethodGenerateAndWaitOverridesWait(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait sets wait itself, without changing the caller's params."""
    requests_mock.post(POST_URL, json=ok(mockJob()))
    params = {"messages": "hello", "wait": 3}

    ai().generateAndWait(params, {"timeout": 10})

    assert requests_mock.last_request.json()["wait"] == 10
    assert params == {"messages": "hello", "wait": 3}


@pytest.mark.parametrize("status", ["completed", "incomplete", "failed"])
def testAIMethodGenerateAndWaitFinalStatusFromPost(
    requests_mock: Mocker, clock: FakeClock, status: str
) -> None:
    """Test generateAndWait returns a finished job from the POST without polling."""
    requests_mock.post(POST_URL, json=ok(mockPendingJob(status)))

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 60})

    assert result["status"] == status
    assert requests_mock.call_count == 1
    assert clock.sleeps == []


def testAIMethodGenerateAndWaitRetriesPostWithSameKey(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait retries a POST that failed in transit with the same key."""
    requests_mock.post(
        POST_URL,
        [{"status_code": 500}, {"exc": networkError()}, {"json": ok(mockJob())}],
    )

    result = ai().generateAndWait({"messages": "hello"}, {"idempotencyKey": "my-key"})

    keys = [
        request.json()["idempotency_key"] for request in requests_mock.request_history
    ]
    assert keys == ["my-key", "my-key", "my-key"]
    assert clock.sleeps == [1, 2]
    assert result["status"] == "completed"


def testAIMethodGenerateAndWaitBackoffStopsAtPollInterval(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait doubles the pause between retries up to the poll interval."""
    failures = [{"status_code": 502}] * 5
    requests_mock.post(POST_URL, [*failures, {"json": ok(mockJob())}])

    result = ai().generateAndWait({"messages": "hello"})

    assert clock.sleeps == [1, 2, 4, 5, 5]
    assert result["status"] == "completed"


def testAIMethodGenerateAndWaitBackoffResetsAfterSuccess(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait starts the retry pause over after a request succeeds."""
    requests_mock.post(POST_URL, [{"status_code": 502}, {"json": ok(mockPendingJob())}])
    requests_mock.get(GET_URL, [{"status_code": 503}, {"json": ok(mockJob())}])

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 60})

    assert clock.sleeps == [1, 5, 1]
    assert result["status"] == "completed"


def testAIMethodGenerateAndWaitRetriesPollWithGet(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait retries a failed poll with one GET per attempt, not a new POST."""
    post = requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )
    get = requests_mock.get(GET_URL, [{"exc": networkError()}, {"json": ok(mockJob())}])

    result = ai().generateAndWait({"messages": "hello"}, {"timeout": 40})

    assert post.call_count == 1
    assert get.call_count == 2
    assert clock.sleeps == near([5, 1])
    assert get.request_history[0].timeout == near(13)
    assert result["status"] == "completed"


def testAIMethodGenerateAndWaitPostRejection(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait raises at once when the POST gets a 4xx."""
    requests_mock.post(POST_URL, status_code=400, json=apiError("Invalid body"))

    with pytest.raises(TagoIORequestError, match="Invalid body"):
        ai().generateAndWait({"messages": "hello"}, {"timeout": 60})

    assert requests_mock.call_count == 1
    assert clock.sleeps == []


def testAIMethodGenerateAndWaitPollRejection(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait raises at once when a poll gets a 4xx."""
    requests_mock.post(
        POST_URL, status_code=202, json=clock.respondAfter(25, ok(mockPendingJob()))
    )
    get = requests_mock.get(
        GET_URL, status_code=404, json=apiError("AI generation not found")
    )

    with pytest.raises(TagoIORequestError, match="AI generation not found"):
        ai().generateAndWait({"messages": "hello"}, {"timeout": 60})

    assert get.call_count == 1


def testAIMethodGenerateAndWaitStopsRetryingAtDeadline(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait raises the transport error when no job started by the deadline."""
    requests_mock.post(
        POST_URL, status_code=502, json=clock.respondAfter(25, apiError("Bad Gateway"))
    )

    with pytest.raises(TagoIORequestError) as raised:
        ai().generateAndWait({"messages": "hello"}, {"timeout": 25})

    assert raised.value.status == 502
    assert requests_mock.call_count == 1
    assert clock.sleeps == []


def testAIMethodGenerateAndWaitCutsRetryPauseAtDeadline(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait pauses only until the deadline, then makes one last attempt."""
    requests_mock.post(
        POST_URL,
        status_code=502,
        json=clock.respondAfter(24.5, apiError("Bad Gateway")),
    )

    with pytest.raises(TagoIORequestError):
        ai().generateAndWait({"messages": "hello"}, {"timeout": 25})

    assert clock.sleeps == near([0.5])
    assert requests_mock.call_count == 2
    assert requests_mock.last_request.json()["wait"] == 0
    assert requests_mock.last_request.timeout == near(3)


def testAIMethodGenerateAndWaitStalledRequestAtZeroTimeout(
    requests_mock: Mocker, clock: FakeClock
) -> None:
    """Test generateAndWait with no time left raises after one stalled request."""
    requests_mock.post(POST_URL, exc=requests.exceptions.ReadTimeout("Read timed out."))

    with pytest.raises(TagoIORequestError) as raised:
        ai().generateAndWait({"messages": "hello"}, {"timeout": 0})

    assert raised.value.status is None
    assert requests_mock.call_count == 1
    assert clock.sleeps == []


@pytest.mark.parametrize(("timeout", "requestTimeout"), [(0, 3), (10, 13), (60, 28)])
def testAIMethodGenerateAndWaitLimitsRequestTimeout(
    requests_mock: Mocker, clock: FakeClock, timeout: float, requestTimeout: float
) -> None:
    """Test generateAndWait limits each request to the time left plus a short grace."""
    requests_mock.post(POST_URL, json=ok(mockJob()))

    ai().generateAndWait({"messages": "hello"}, {"timeout": timeout})

    assert requests_mock.last_request.timeout == near(requestTimeout)


@pytest.mark.parametrize("timeout", [-1, float("nan"), float("inf")])
def testAIMethodGenerateAndWaitInvalidTimeout(
    requests_mock: Mocker, timeout: float
) -> None:
    """Test generateAndWait rejects an invalid timeout before calling the API."""
    with pytest.raises(ValueError, match="timeout"):
        ai().generateAndWait({"messages": "hello"}, {"timeout": timeout})

    assert requests_mock.call_count == 0
