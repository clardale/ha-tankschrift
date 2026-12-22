"""Tankschrift: de goedkoopste pomp in de buurt en de brandstofprijs per land, zonder account of sleutel."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import PompenCoordinator, TankschriftEntry, maak_coordinator

PLATFORMS = [Platform.SENSOR]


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
