"""Ophalen: de kaartvakken rond een plek (vast of een apparaat dat beweegt) en de prijzen per land."""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_LAND,
    CONF_SOORT,
    CONF_STRAAL,
    CONF_VOLG,
    DAGEN_URL,
    INTERVAL,
    LANDEN_URL,
    SOORT_LAND,
    SOORT_VOLG,
    STRAAL_STANDAARD,
    TEGEL_URL,
    VERPLAATST_KM,
)
from .pompen import Prijs, afstand_km, in_straal, tegels_rond

_LOGGER = logging.getLogger(__name__)
_TIJD = ClientTimeout(total=20)

type TankschriftEntry = ConfigEntry[PompenCoordinator | LandCoordinator]


async def haal_json(hass: HomeAssistant, url: str) -> Any | None:
    """De JSON op dit adres, of None als het adres niet bestaat (een vak zonder pompen)."""
    async with async_get_clientsession(hass).get(url, timeout=_TIJD) as antwoord:
        if antwoord.status == 404:
            return None
        antwoord.raise_for_status()
        return await antwoord.json()


async def haal_pompen(
    hass: HomeAssistant, breedte: float, lengte: float, straal: float
) -> list[list]:
    """Alle pompen in de vakken die de straal raakt; de server ziet alleen vaknummers, niet je plek."""
    lijsten = await asyncio.gather(
        *(haal_json(hass, TEGEL_URL.format(tegel=t)) for t in tegels_rond(breedte, lengte, straal))
    )
    return [rij for lijst in lijsten for rij in lijst or []]


class PompenCoordinator(DataUpdateCoordinator[dict[str, list[Prijs]]]):
    """De prijzen in een straal; volgt het een apparaat, dan rekent het opnieuw als dat apparaat beweegt."""

    config_entry: TankschriftEntry

    def __init__(self, hass: HomeAssistant, entry: TankschriftEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=INTERVAL,
        )
        self.straal: float = entry.options.get(
            CONF_STRAAL, entry.data.get(CONF_STRAAL, STRAAL_STANDAARD)
        )
        self.volg: str | None = (
            entry.data[CONF_VOLG] if entry.data[CONF_SOORT] == SOORT_VOLG else None
        )
        self.midden: tuple[float, float] | None = None
        self._vakken: dict[str, tuple[datetime, list[list]]] = {}
        self._dagen: tuple[datetime, dict[str, str]] | None = None

    def plek(self) -> tuple[float, float] | None:
        """Waar we nu zoeken; None als het gevolgde apparaat geen locatie heeft."""
        if self.volg is None:
            return self.config_entry.data[CONF_LATITUDE], self.config_entry.data[CONF_LONGITUDE]
        staat = self.hass.states.get(self.volg)
        if staat is None:
            return None
        breedte = staat.attributes.get(ATTR_LATITUDE)
        lengte = staat.attributes.get(ATTR_LONGITUDE)
        if breedte is None or lengte is None:
            return None
        return float(breedte), float(lengte)

    @callback
    def volg_bewegingen(self) -> None:
        """Reken opnieuw zodra het gevolgde apparaat meer dan een kilometer verderop is."""
        if self.volg is None:
            return
        self.config_entry.async_on_unload(
            async_track_state_change_event(self.hass, [self.volg], self._bewogen)
        )

    async def _bewogen(self, _: Event) -> None:
        nu = self.plek()
        if nu is None or (
            self.midden is not None and afstand_km(*self.midden, *nu) < VERPLAATST_KM
        ):
            return
        await self.async_request_refresh()

    async def _vak(self, tegel: str, nu: datetime) -> list[list]:
        bewaard = self._vakken.get(tegel)
        if bewaard and nu - bewaard[0] < INTERVAL * 0.9:
            return bewaard[1]
        lijst = await haal_json(self.hass, TEGEL_URL.format(tegel=tegel)) or []
        self._vakken[tegel] = (nu, lijst)
        return lijst

    async def _prijsdagen(self, nu: datetime) -> dict[str, str]:
        if self._dagen is None or nu - self._dagen[0] >= INTERVAL * 0.9:
            self._dagen = (nu, await haal_json(self.hass, DAGEN_URL) or {})
        return self._dagen[1]

    async def _async_update_data(self) -> dict[str, list[Prijs]]:
        plek = self.plek()
        nu = dt_util.utcnow()
        if plek is None:
            self.midden = None
            return in_straal([], 0, 0, 0, {}, nu.date())
        namen = tegels_rond(*plek, self.straal)
        try:
            dagen = await self._prijsdagen(nu)
            lijsten = await asyncio.gather(*(self._vak(n, nu) for n in namen))
        except (ClientError, TimeoutError, ValueError) as fout:
            raise UpdateFailed(f"tankschrift.nl niet bereikbaar: {fout}") from fout
        self._vakken = {n: v for n, v in self._vakken.items() if n in namen}
        self.midden = plek
        return in_straal(
            [rij for lijst in lijsten for rij in lijst],
            *plek,
            self.straal,
            dagen,
            dt_util.now().date(),
        )


class LandCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    """De landprijs per brandstof: `{"diesel": {"prijs": ..., "dag": ..., "week_eerder": ...}}`."""

    config_entry: TankschriftEntry

    def __init__(self, hass: HomeAssistant, entry: TankschriftEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=INTERVAL,
        )
        self.land: str = entry.data[CONF_LAND]
        self.uitleg: dict[str, str] = {}

    async def _async_update_data(self) -> dict[str, dict]:
        try:
            alles = await haal_json(self.hass, LANDEN_URL)
            land = alles["landen"][self.land]
            self.uitleg = {"soort_prijs": land["soort"], "bron": land["bron"]}
            return land["prijzen"]
        except (ClientError, TimeoutError, ValueError) as fout:
            raise UpdateFailed(f"tankschrift.nl niet bereikbaar: {fout}") from fout
        except (KeyError, TypeError) as fout:
            raise UpdateFailed(f"geen landprijs voor {self.land}") from fout


def maak_coordinator(
    hass: HomeAssistant, entry: TankschriftEntry
) -> PompenCoordinator | LandCoordinator:
    """De coordinator die bij de soort van deze instelling hoort."""
    if entry.data[CONF_SOORT] == SOORT_LAND:
        return LandCoordinator(hass, entry)
    return PompenCoordinator(hass, entry)
