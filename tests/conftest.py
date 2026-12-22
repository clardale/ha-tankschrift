import pytest


@pytest.fixture(autouse=True)
def eigen_integraties(enable_custom_integrations):
    yield
