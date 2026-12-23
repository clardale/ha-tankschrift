from unittest.mock import AsyncMock, Mock

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
import pytest


@pytest.fixture(autouse=True)
def eigen_integraties(enable_custom_integrations):
    yield


@pytest.fixture
def zonder_webserver(hass):
    """Het pakket van de voorkant (ruim 50 MB) hoeft niet mee: alleen vastleggen wat het kaartje aanmeldt."""
    hass.config.components.add("frontend")
    hass.config.components.add("http")
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    hass.http = Mock(async_register_static_paths=AsyncMock())
