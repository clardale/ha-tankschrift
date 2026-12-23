"""Sensoren: goedkoopste en gewone prijs in de buurt, of de prijs van een land."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import BRANDSTOFFEN, BRONNEN, DOMEIN, SITE
from .coordinator import LandCoordinator, PompenCoordinator, TankschriftEntry
from .pompen import Prijs, gewone_prijs

PARALLEL_UPDATES = 0
EENHEID = "€/L"
IN_LIJST = 5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TankschriftEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if isinstance(coordinator, LandCoordinator):
        async_add_entities(Landprijs(coordinator, b) for b in BRANDSTOFFEN if b in coordinator.data)
        return
    async_add_entities(
        soort(coordinator, b) for b in BRANDSTOFFEN for soort in (Goedkoopste, GewonePrijs)
    )


class _Prijssensor(CoordinatorEntity, SensorEntity):
    """Wat elke prijs deelt: euro per liter, drie cijfers, een eigen apparaat per instelling."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:gas-station"
    _attr_native_unit_of_measurement = EENHEID
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    voorvoegsel = ""

    def __init__(self, coordinator, brandstof: str) -> None:
        super().__init__(coordinator)
        self.brandstof = brandstof
        entry = coordinator.config_entry
        self._attr_translation_key = f"{self.voorvoegsel}_{brandstof}"
        self._attr_unique_id = f"{entry.entry_id}_{self.voorvoegsel}_{brandstof}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMEIN, entry.entry_id)},
            name=f"Tankschrift {entry.title}",
            manufacturer="Tankschrift",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"{SITE}/?van=home-assistant",
        )


def _regel(p: Prijs) -> dict[str, Any]:
    return {
        "prijs": p.prijs,
        "pomp": p.naam,
        "adres": p.adres,
        "plaats": p.plaats,
        "afstand_km": p.afstand_km,
        "dag": p.dag.isoformat() if p.dag else None,
        ATTR_LATITUDE: p.breedte,
        ATTR_LONGITUDE: p.lengte,
    }


class _InDeBuurt(_Prijssensor):
    coordinator: PompenCoordinator

    @property
    def prijzen(self) -> list[Prijs]:
        return self.coordinator.data[self.brandstof]


class Goedkoopste(_InDeBuurt):
    """De laagste prijs in de straal; met breedte en lengte, zodat de pomp op de kaart kan."""

    voorvoegsel = "goedkoopste"

    @property
    def native_value(self) -> float | None:
        return self.prijzen[0].prijs if self.prijzen else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.prijzen:
            return {"attribution": "Tankschrift.nl"}
        p = self.prijzen[0]
        bron = BRONNEN.get(p.land or "")
        return {
            **{k: v for k, v in _regel(p).items() if k != "prijs"},
            "route": f"https://www.google.com/maps/dir/?api=1&destination={p.breedte},{p.lengte}",
            "gewone_prijs": gewone_prijs(self.prijzen),
            "goedkoopste_vijf": [_regel(x) for x in self.prijzen[:IN_LIJST]],
            "attribution": f"Tankschrift.nl; bron: {bron}" if bron else "Tankschrift.nl",
        }


class GewonePrijs(_InDeBuurt):
    """De middelste prijs in de straal: wat je betaalt als je niet oplet."""

    voorvoegsel = "gewoon"
    _attr_icon = "mdi:gas-station-outline"

    @property
    def native_value(self) -> float | None:
        return gewone_prijs(self.prijzen)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        landen = sorted({p.land for p in self.prijzen if p.land in BRONNEN})
        bron = "; ".join(BRONNEN[la] for la in landen)
        return {
            "pompen": len(self.prijzen),
            "straal_km": self.coordinator.straal,
            "attribution": f"Tankschrift.nl; bron: {bron}" if bron else "Tankschrift.nl",
        }


class Landprijs(_Prijssensor):
    """De prijs van een land, met het verschil met een week eerder."""

    voorvoegsel = "land"
    coordinator: LandCoordinator

    @property
    def native_value(self) -> float | None:
        return (self.coordinator.data.get(self.brandstof) or {}).get("prijs")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        rij = self.coordinator.data.get(self.brandstof) or {}
        eerder = rij.get("week_eerder")
        return {
            "dag": rij.get("dag"),
            "week_eerder": eerder,
            "verschil_week": round(rij["prijs"] - eerder, 3) if eerder is not None else None,
            "soort_prijs": self.coordinator.uitleg.get("soort_prijs"),
            "attribution": f"Tankschrift.nl; bron: {self.coordinator.uitleg.get('bron')}",
        }
