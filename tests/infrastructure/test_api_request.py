import pytest
import requests
import urllib3

from requests_mock.mocker import Mocker

from tagoio_sdk.infrastructure.api_request import TagoIORequestError
from tagoio_sdk.infrastructure.api_request import apiRequest
from tagoio_sdk.infrastructure.api_request import isTransportError


URL = "https://api.tago.io/device"


def callApi(**overrides) -> dict:
    return apiRequest(
        {
            "url": "https://api.tago.io",
            "path": "/device",
            "method": "GET",
            "headers": {"token": "your_token_value"},
            **overrides,
        }
    )


def connectionRefused() -> requests.exceptions.ConnectionError:
    """The error requests raises when it cannot connect."""
    return requests.exceptions.ConnectionError(
        urllib3.exceptions.MaxRetryError(None, "/device", "connection refused")
    )


@pytest.fixture
def sleeps(monkeypatch) -> list:
    """Records the pauses between attempts instead of waiting."""
    recorded = []
    monkeypatch.setattr("time.sleep", recorded.append)
    return recorded


def testApiRequestRejectionCarriesStatusAndIsNotRetried(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A 4xx raises the API message with its status after a single attempt."""
    requests_mock.get(
        URL, status_code=404, json={"status": False, "message": "Device not found"}
    )

    with pytest.raises(TagoIORequestError) as raised:
        callApi()

    assert raised.value.message == "Device not found"
    assert raised.value.status == 404
    assert requests_mock.call_count == 1
    assert sleeps == []


def testApiRequestNonJsonResponseCarriesStatus(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A response that is not JSON, such as a gateway error page, keeps its status."""
    requests_mock.get(
        URL, status_code=502, reason="Bad Gateway", text="<html>Bad Gateway</html>"
    )

    with pytest.raises(TagoIORequestError) as raised:
        callApi()

    assert raised.value.message == "Bad Gateway"
    assert raised.value.status == 502
    assert requests_mock.call_count == 1


def testApiRequestNonObjectBodyIsInvalidResponse(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A 2xx whose body is not a JSON object raises instead of being read as a result."""
    requests_mock.get(URL, json=["not", "an", "object"])

    with pytest.raises(TagoIORequestError) as raised:
        callApi()

    assert raised.value.message == "Invalid response"
    assert raised.value.status == 200
    assert requests_mock.call_count == 1


def testApiRequestServerErrorWithoutMessageUsesReason(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A 5xx JSON answer with no API message raises with the HTTP reason."""
    requests_mock.get(
        URL, status_code=500, reason="Internal Server Error", json={"error": "boom"}
    )

    with pytest.raises(TagoIORequestError) as raised:
        callApi()

    assert raised.value.message == "Internal Server Error"
    assert raised.value.status == 500
    assert requests_mock.call_count == 1


def testApiRequestDoesNotRetryErrorsThatWouldRepeat(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A failure that is not a network problem, such as an invalid header, is raised as it is."""
    requests_mock.get(URL, exc=requests.exceptions.InvalidHeader("Invalid header"))

    with pytest.raises(requests.exceptions.InvalidHeader):
        callApi()

    assert requests_mock.call_count == 1
    assert sleeps == []


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ReadTimeout("Read timed out."),
        requests.exceptions.ConnectionError("Connection aborted."),
        requests.exceptions.ChunkedEncodingError("Connection broken"),
    ],
)
def testApiRequestDoesNotResendAfterReachingServer(
    requests_mock: Mocker, sleeps: list, error: Exception
) -> None:
    """A request that may have been processed is not sent again."""
    requests_mock.post(URL, exc=error)

    with pytest.raises(TagoIORequestError) as raised:
        callApi(method="POST", body={"variable": "temperature", "value": 21})

    assert raised.value.message == str(error)
    assert raised.value.status is None
    assert requests_mock.call_count == 1
    assert sleeps == []


def testApiRequestRetriesFailedConnection(requests_mock: Mocker, sleeps: list) -> None:
    """A request that never reached the server is retried, pausing only between attempts."""
    requests_mock.get(URL, exc=connectionRefused())

    with pytest.raises(TagoIORequestError) as raised:
        callApi(attempts=3)

    assert raised.value.message == "connection refused"
    assert raised.value.status is None
    assert requests_mock.call_count == 3
    assert sleeps == [1.5, 1.5]


def testApiRequestSucceedsAfterFailedConnection(
    requests_mock: Mocker, sleeps: list
) -> None:
    """A request that could not connect and then succeeds returns the result."""
    requests_mock.get(
        URL,
        [
            {"exc": connectionRefused()},
            {"json": {"status": True, "result": {"id": "device_id"}}},
        ],
    )

    assert callApi() == {"id": "device_id"}
    assert sleeps == [1.5]


def testApiRequestSingleAttemptDoesNotSleep(
    requests_mock: Mocker, sleeps: list
) -> None:
    """With one attempt, a failure raises without pausing."""
    requests_mock.get(URL, exc=connectionRefused())

    with pytest.raises(TagoIORequestError):
        callApi(attempts=1)

    assert requests_mock.call_count == 1
    assert sleeps == []


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (TagoIORequestError("Read timed out."), True),
        (TagoIORequestError("Internal Server Error", 500), True),
        (TagoIORequestError("Bad Gateway", 502), True),
        (TagoIORequestError("Too Many Requests", 429), False),
        (TagoIORequestError("Device not found", 404), False),
        (TagoIORequestError("Invalid body", 200), False),
        (ValueError("not a request error"), False),
    ],
)
def testIsTransportError(error: Exception, expected: bool) -> None:
    """Only timeouts, network errors and 5xx count as transport failures."""
    assert isTransportError(error) is expected
