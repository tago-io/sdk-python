import json
import os
import platform
import time

from typing import Literal
from typing import Optional
from typing import TypedDict

import requests

from urllib3.exceptions import MaxRetryError

from tagoio_sdk import __version__
from tagoio_sdk import config


class RequestParams(TypedDict):
    method: Literal["post", "get", "put", "delete"]
    url: str
    path: str
    headers: dict[str, str]
    body: Optional[any]
    params: Optional[any]
    headers: Optional[any]
    timeout: Optional[float]
    attempts: Optional[int]


# ? Failures of the network, raised as TagoIORequestError with no status.
# ? Anything else, such as an invalid header, is raised as it is.
NETWORK_ERRORS = (
    requests.exceptions.ConnectionError,
    requests.exceptions.Timeout,
    requests.exceptions.ChunkedEncodingError,
)


class TagoIORequestError(Exception):
    """Exception raised for TagoIO API errors.

    Attributes:
        message -- explanation of the error
        status -- HTTP status of the response, or None when no response arrived
    """

    def __init__(self, message: str = "Internal Error", status: Optional[int] = None):
        self.message = message
        self.status = status
        super().__init__(self.message)


def isTransportError(error: Exception) -> bool:
    """
    Whether a request failed in transit (timeout, network error, or 5xx)
    instead of being rejected by the API (4xx).
    """
    if not isinstance(error, TagoIORequestError):
        return False
    return error.status is None or error.status >= 500


def getUserAgent() -> str:
    systemBanner = "(External; Python/{} {})".format(
        platform.python_version(), platform.platform()
    )
    banner = (
        "(Running at TagoIO)"
        if os.environ.get("T_ANALYSIS_CONTEXT") is not None
        else systemBanner
    )

    banner = "TagoIO-SDK|Python|{} {}".format(__version__, banner)
    return banner


class ResultHandlerResponse(TypedDict):
    data: Optional[any]
    error: Optional[str]
    status: int


def resultHandler(req: requests.Response) -> ResultHandlerResponse:
    try:
        responseJson = req.json()
    except requests.exceptions.JSONDecodeError:
        responseJson = None

    isErrorStatus = req.status_code >= 400
    if not isinstance(responseJson, dict):
        # ? Not an API answer, such as an HTML error page from a gateway.
        reason = req.reason if isErrorStatus else None
        return {"error": reason or "Invalid response", "status": req.status_code}

    if responseJson.get("status") is False or isErrorStatus:
        message = responseJson.get("message") or req.reason
        return {"error": message, "status": req.status_code}

    return {"data": responseJson.get("result"), "status": req.status_code}


def failedToConnect(error: Exception) -> bool:
    """
    Whether the request never reached the server: refused connection, DNS
    failure, or connect timeout. requests reports these, and only these, as
    urllib3's MaxRetryError.
    """
    cause = error.args[0] if error.args else None
    return isinstance(cause, MaxRetryError)


def networkErrorMessage(error: Exception) -> str:
    """Message for a request that got no response, such as a timeout."""
    cause = error.args[0] if error.args else None
    return str(getattr(cause, "reason", None) or error)


def apiRequest(requestParams: RequestParams) -> dict[str, any]:
    sessionHTTP = requests.Session()
    sessionHTTP.headers.update(
        {
            **requestParams["headers"],
            "user-agent": getUserAgent(),
            "content-type": "application/json",
        }
    )

    url = "{}{}".format(requestParams["url"], requestParams["path"])
    dataBody = json.dumps(requestParams.get("body"), default=str)
    if dataBody == "null":
        dataBody = None

    def request() -> ResultHandlerResponse:
        return resultHandler(
            sessionHTTP.request(
                method=requestParams["method"],
                url=url,
                data=dataBody,
                params=requestParams.get("params"),
                timeout=requestParams.get("timeout")
                or config.tagoSDKconfig["requestTimeout"],
            )
        )

    result = None
    resulterror = None
    status = None
    attempts = requestParams.get("attempts") or config.tagoSDKconfig["requestAttempts"]
    for attempt in range(attempts):
        if attempt > 0:
            time.sleep(1.5)
        try:
            resultBack = request()
            status = resultBack["status"]
            if resultBack.get("error") is not None:
                resulterror = resultBack.get("error")
            else:
                result = resultBack.get("data")
            break
        except NETWORK_ERRORS as error:
            resulterror = networkErrorMessage(error)
            # ? Only a request that never reached the server is sent again. One
            # ? that did, such as a read timeout, may already have been processed.
            if not failedToConnect(error):
                break

    if result is None:
        raise TagoIORequestError(resulterror, status)

    return result
