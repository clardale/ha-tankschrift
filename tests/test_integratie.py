from datetime import timedelta
import json
from pathlib import Path

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.tankschrift.const import DAGEN_URL, DOMEIN, LANDEN, LANDEN_URL, TEGEL_URL
from custom_components.tankschrift.pompen import tegels_rond

NICE = (43.70, 7.26)
MADRID = (40.42, -3.70)
pytestmark = pytest.mark.usefixtures("zonder_webserver")
PLEK = {"soort": "plek", "latitude": NICE[0], "longitude": NICE[1], "straal": 5}
LANDPRIJZEN = {
    "landen": {
        "nl": {
            "soort": "gemiddelde per dag",
            "bron": "CBS",
            "prijzen": {
                "diesel": {"prijs": 2.05, "dag": "2026-12-14", "week_eerder": 2.15},
                "benzine": {"prijs": 2.08, "dag": "2026-12-14", "week_eerder": None},
            },
        }
    }
}


def zet_vakken(mock, plek, rijen, straal=5):
    """Alle rijen in het eerste vak; de andere vakken bestaan niet (404), zoals op zee."""
    for i, vak in enumerate(tegels_rond(*plek, straal)):
        url = TEGEL_URL.format(tegel=vak)
        mock.get(url, json=rijen) if i == 0 else mock.get(url, status=404)


@pytest.fixture
def site(aioclient_mock):
    gisteren = (dt_util.now().date() - timedelta(days=1)).isoformat()
    aioclient_mock.get(DAGEN_URL, json={"fr": gisteren, "es": gisteren})
    aioclient_mock.get(LANDEN_URL, json=LANDPRIJZEN)
    zet_vakken(
        aioclient_mock,
        NICE,
        [
            [43.71, 7.26, "Total", "Rue 1", "Nice", [1.65, 0], [1.80, 0], None, "fr"],
            [43.69, 7.25, "Leclerc", "Rue 2", "Nice", [1.55, 1], None, None, "fr"],
            [43.70, 7.27, "Esso", "Rue 3", "Nice", [1.75, 0], [1.90, 0], None, "fr"],
        ],
    )
    zet_vakken(
        aioclient_mock,
        MADRID,
        [[40.42, -3.70, "Ballenoil", "Calle 1", "Madrid", [1.35, 0], None, None, "es"]],
    )
    return aioclient_mock


async def start(hass, data, titel="Nice"):
    entry = MockConfigEntry(domain=DOMEIN, data=data, title=titel)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_plek_geeft_goedkoopste_en_gewone_prijs(hass, site):
    entry = await start(hass, PLEK)
    diesel = hass.states.get("sensor.tankschrift_nice_cheapest_diesel")
    assert diesel.state == "1.55"
    assert diesel.attributes["pomp"] == "Leclerc"
    assert diesel.attributes["latitude"] == 43.69
    assert diesel.attributes["unit_of_measurement"] == "€/L"
    assert [x["prijs"] for x in diesel.attributes["goedkoopste_vijf"]] == [1.55, 1.65, 1.75]
    assert diesel.attributes["gewone_prijs"] == 1.65
    assert diesel.attributes["goedkoopste_vijf"][1]["latitude"] == 43.71
    assert "data.gouv.fr" in diesel.attributes["attribution"]
    gewoon = hass.states.get("sensor.tankschrift_nice_typical_price_diesel")
    assert gewoon.state == "1.65" and gewoon.attributes["pompen"] == 3
    assert hass.states.get("sensor.tankschrift_nice_cheapest_lpg").state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_kaartje_wordt_een_keer_aangemeld(hass, site):
    await start(hass, PLEK)
    await start(hass, {"soort": "land", "land": "nl"}, "Nederland")
    hass.http.async_register_static_paths.assert_awaited_once()
    (pad,) = hass.http.async_register_static_paths.await_args.args[0]
    assert Path(pad.path).is_file()
    versie = json.loads((Path(pad.path).parents[1] / "manifest.json").read_text())["version"]
    assert hass.data[DATA_EXTRA_MODULE_URL] == {f"{pad.url_path}?v={versie}"}


async def test_site_weg_geeft_nieuwe_poging(hass, aioclient_mock):
    aioclient_mock.get(DAGEN_URL, status=503)
    entry = await start(hass, PLEK)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_verversen_na_drie_uur(hass, site, freezer):
    await start(hass, PLEK)
    eerst = site.call_count
    freezer.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert site.call_count == eerst
    freezer.tick(timedelta(hours=2, minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert site.call_count > eerst


async def test_volgt_de_camper(hass, site):
    hass.states.async_set(
        "device_tracker.camper", "not_home", {"latitude": 43.7, "longitude": 7.26}
    )
    await start(
        hass, {"soort": "volg", "volg": "device_tracker.camper", "straal": 5}, titel="Camper"
    )
    wie = "sensor.tankschrift_camper_cheapest_diesel"
    assert hass.states.get(wie).attributes["plaats"] == "Nice"
    hass.states.async_set(
        "device_tracker.camper", "not_home", {"latitude": MADRID[0], "longitude": MADRID[1]}
    )
    await hass.async_block_till_done()
    assert hass.states.get(wie).state == "1.35"
    na = site.call_count
    hass.states.async_set(
        "device_tracker.camper", "not_home", {"latitude": 40.421, "longitude": -3.70}
    )
    await hass.async_block_till_done()
    assert site.call_count == na  # 100 meter verder: niets opnieuw


async def test_camper_zonder_locatie_is_onbekend(hass, site):
    hass.states.async_set("device_tracker.camper", "unknown")
    await start(
        hass, {"soort": "volg", "volg": "device_tracker.camper", "straal": 5}, titel="Camper"
    )
    assert hass.states.get("sensor.tankschrift_camper_cheapest_diesel").state == "unknown"


async def test_landprijs(hass, site):
    await start(hass, {"soort": "land", "land": "nl"}, titel="NL")
    diesel = hass.states.get("sensor.tankschrift_nl_price_diesel")
    assert diesel.state == "2.05"
    assert diesel.attributes["verschil_week"] == -0.1
    assert diesel.attributes["dag"] == "2026-12-14"
    assert (
        hass.states.get("sensor.tankschrift_nl_price_petrol_95").attributes["verschil_week"] is None
    )
    assert hass.states.get("sensor.tankschrift_nl_price_lpg") is None


async def kies(hass, stap):
    r = await hass.config_entries.flow.async_init(DOMEIN, context={"source": "user"})
    assert r["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": stap})


async def test_instellen_plek(hass, site):
    r = await kies(hass, "plek")
    plek = {"latitude": NICE[0], "longitude": NICE[1], "radius": 5000}
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"name": "Nice", "location": plek}
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY and r["data"] == PLEK
    r = await kies(hass, "plek")
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"name": "Nice", "location": plek}
    )
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("plek", "straal", "status", "fout"),
    [
        ((52.37, 4.90), 5000, 404, "geen_pompen"),
        ((52.37, 4.90), 5000, 503, "geen_verbinding"),
        (NICE, 60000, 404, "straal"),
    ],
)
async def test_instellen_fouten(hass, aioclient_mock, plek, straal, status, fout):
    for vak in tegels_rond(*plek, straal / 1000):
        aioclient_mock.get(TEGEL_URL.format(tegel=vak), status=status)
    r = await kies(hass, "plek")
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"],
        {
            "name": "x",
            "location": {"latitude": plek[0], "longitude": plek[1], "radius": straal},
        },
    )
    assert r["type"] is FlowResultType.FORM and r["errors"] == {"base": fout}


async def test_instellen_land_en_volg(hass, site):
    r = await kies(hass, "land")
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"land": "nl"})
    assert r["type"] is FlowResultType.CREATE_ENTRY and r["title"] == "NL"
    hass.states.async_set("device_tracker.camper", "home", {"friendly_name": "Camper"})
    r = await kies(hass, "volg")
    r = await hass.config_entries.flow.async_configure(
        r["flow_id"], {"volg": "device_tracker.camper", "straal": 10}
    )
    assert r["type"] is FlowResultType.CREATE_ENTRY and r["title"] == "Camper"


async def test_straal_aanpassen(hass, site):
    entry = await start(hass, PLEK)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(r["flow_id"], {"straal": 1})
    await hass.async_block_till_done()
    assert (
        hass.states.get("sensor.tankschrift_nice_typical_price_diesel").attributes["straal_km"] == 1
    )


def test_vertalingen_hebben_dezelfde_sleutels():
    def sleutels(d, pad=""):
        return {
            s
            for k, v in d.items()
            for s in (sleutels(v, f"{pad}/{k}") if isinstance(v, dict) else {f"{pad}/{k}"})
        }

    map_ = Path(__file__).parents[1] / "custom_components/tankschrift"
    basis = json.loads((map_ / "strings.json").read_text())
    assert set(basis["selector"]["land"]["options"]) == set(LANDEN)
    for taal in ("nl", "en", "de"):
        assert sleutels(json.loads((map_ / f"translations/{taal}.json").read_text())) == sleutels(
            basis
        )
