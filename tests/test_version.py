from importlib.metadata import version

import tagoio_sdk

from tagoio_sdk.infrastructure.api_request import getUserAgent


def test_version_matches_package_metadata():
    assert tagoio_sdk.__version__ == version("tagoio-sdk")


def test_user_agent_reports_package_version():
    assert getUserAgent().startswith(f"TagoIO-SDK|Python|{version('tagoio-sdk')} ")
