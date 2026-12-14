from importlib.metadata import PackageNotFoundError
from importlib.metadata import version


try:
    __version__ = version("tagoio-sdk")
except PackageNotFoundError:
    # Source copied into a project without pip install has no package metadata.
    __version__ = "unknown"

from .modules.Analysis.Analysis import Analysis
from .modules.Device.Device import Device
from .modules.Resources.AccountDeprecated import AccountDeprecated as Account
from .modules.Resources.Resources import Resources
from .modules.Services.Services import Services


__all__ = ["Analysis", "Device", "Account", "Resources", "Services"]
