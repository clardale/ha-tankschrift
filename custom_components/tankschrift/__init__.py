"""Tankschrift: de goedkoopste pomp in de buurt en de brandstofprijs per land, zonder account of sleutel."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMEIN, KAART_URL
from .coordinator import PompenCoordinator, TankschriftEntry, maak_coordinator

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMEIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Zet het dashboardkaartje klaar; de versie in het adres haalt na een update de oude uit de cache."""
    bestand = Path(__file__).parent / "frontend" / "tankschrift-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(KAART_URL, str(bestand))])
    versie = (await async_get_integration(hass, DOMEIN)).version
    add_extra_js_url(hass, f"{KAART_URL}?v={versie}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TankschriftEntry) -> bool:
    coordinator = maak_coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    if isinstance(coordinator, PompenCoordinator):
        coordinator.volg_bewegingen()
    entry.async_on_unload(entry.add_update_listener(_herladen))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _herladen(hass: HomeAssistant, entry: TankschriftEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TankschriftEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
