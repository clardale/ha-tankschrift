"""Instellen: pompen rond een plek, pompen rond een apparaat dat beweegt, of de prijs van een land."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import (
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_RADIUS,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
import voluptuous as vol

from .const import (
    CONF_LAND,
    CONF_SOORT,
    CONF_STRAAL,
    CONF_VOLG,
    DOMEIN,
    LANDEN,
    SOORT_LAND,
    SOORT_PLEK,
    SOORT_VOLG,
    STRAAL_MAX,
    STRAAL_MIN,
    STRAAL_STANDAARD,
)
from .coordinator import haal_pompen
from .pompen import afstand_km

STRAALKEUZE = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=STRAAL_MIN, max=STRAAL_MAX, step=1, unit_of_measurement="km", mode="slider"
    )
)


class TankschriftConfigFlow(ConfigFlow, domain=DOMEIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return StraalFlow()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        return config_entry.data[CONF_SOORT] != SOORT_LAND

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="user", menu_options=[SOORT_PLEK, SOORT_VOLG, SOORT_LAND]
        )

    async def async_step_plek(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fouten: dict[str, str] = {}
        if user_input is not None:
            plek = user_input[CONF_LOCATION]
            breedte, lengte = plek[CONF_LATITUDE], plek[CONF_LONGITUDE]
            straal = round(plek.get(CONF_RADIUS, STRAAL_STANDAARD * 1000) / 1000, 1)
            if not STRAAL_MIN <= straal <= STRAAL_MAX:
                fouten["base"] = "straal"
            else:
                await self.async_set_unique_id(f"plek_{breedte:.3f}_{lengte:.3f}")
                self._abort_if_unique_id_configured()
                try:
                    rijen = await haal_pompen(self.hass, breedte, lengte, straal)
                except ClientError, TimeoutError, ValueError:
                    fouten["base"] = "geen_verbinding"
                else:
                    if not any(afstand_km(breedte, lengte, r[0], r[1]) <= straal for r in rijen):
                        fouten["base"] = "geen_pompen"
            if not fouten:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_SOORT: SOORT_PLEK,
                        CONF_LATITUDE: breedte,
                        CONF_LONGITUDE: lengte,
                        CONF_STRAAL: straal,
                    },
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): selector.TextSelector(),
                vol.Required(CONF_LOCATION): selector.LocationSelector(
                    selector.LocationSelectorConfig(radius=True, icon="mdi:gas-station")
                ),
            }
        )
        ingevuld = user_input or {
            CONF_LOCATION: {
                CONF_LATITUDE: self.hass.config.latitude,
                CONF_LONGITUDE: self.hass.config.longitude,
                CONF_RADIUS: STRAAL_STANDAARD * 1000,
            }
        }
        return self.async_show_form(
            step_id=SOORT_PLEK,
            data_schema=self.add_suggested_values_to_schema(schema, ingevuld),
            errors=fouten,
        )

    async def async_step_volg(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            volg = user_input[CONF_VOLG]
            await self.async_set_unique_id(f"volg_{volg}")
            self._abort_if_unique_id_configured()
            staat = self.hass.states.get(volg)
            return self.async_create_entry(
                title=staat.name if staat else volg,
                data={CONF_SOORT: SOORT_VOLG, **user_input},
            )
        return self.async_show_form(
            step_id=SOORT_VOLG,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_VOLG): selector.EntitySelector(
                        selector.EntitySelectorConfig(domain=["device_tracker", "person"])
                    ),
                    vol.Required(CONF_STRAAL, default=STRAAL_STANDAARD): STRAALKEUZE,
                }
            ),
        )

    async def async_step_land(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            land = user_input[CONF_LAND]
            await self.async_set_unique_id(f"land_{land}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=land.upper(), data={CONF_SOORT: SOORT_LAND, CONF_LAND: land}
            )
        return self.async_show_form(
            step_id=SOORT_LAND,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_LAND, default="nl"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=LANDEN,
                            translation_key="land",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                            sort=True,
                        )
                    )
                }
            ),
        )


class StraalFlow(OptionsFlow):
    """Achteraf een andere straal kiezen."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        nu = self.config_entry.options.get(CONF_STRAAL, self.config_entry.data[CONF_STRAAL])
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_STRAAL, default=nu): STRAALKEUZE}),
        )
