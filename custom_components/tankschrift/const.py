"""Vaste waarden voor Tankschrift."""

from datetime import timedelta
from typing import Final

DOMEIN: Final = "tankschrift"
SITE: Final = "https://tankschrift.nl"
TEGEL_URL: Final = SITE + "/pompen/{tegel}.json"
DAGEN_URL: Final = SITE + "/data/pompdagen.json"
LANDEN_URL: Final = SITE + "/data/landprijzen.json"
KAART_URL: Final = "/tankschrift/tankschrift-card.js"  # op je eigen Home Assistant

CONF_SOORT: Final = "soort"
CONF_STRAAL: Final = "straal"  # kilometer
CONF_VOLG: Final = "volg"
CONF_LAND: Final = "land"

SOORT_PLEK: Final = "plek"
SOORT_VOLG: Final = "volg"
SOORT_LAND: Final = "land"

STRAAL_MIN: Final = 1
STRAAL_MAX: Final = 25
STRAAL_STANDAARD: Final = 10

# De site bouwt twee keer per dag; vaker vragen levert niets nieuws op.
INTERVAL: Final = timedelta(hours=3)
MAX_DAGEN: Final = 7  # een prijs van meer dan een week oud tonen we niet als prijs van nu
VERPLAATST_KM: Final = 1.0  # zo ver moet een gevolgd apparaat bewegen voor we opnieuw rekenen

BRANDSTOFFEN: Final = ("diesel", "benzine", "lpg")

LANDEN: Final = (
    "at be bg cy cz de dk ee es fi fr gr hr hu ie it lt lu lv mt nl pl pt ro se si sk"
).split()

# De licenties van de bronnen vragen om de naam van de bron; hij staat als attribuut bij elke prijs.
BRONNEN: Final = {
    "fr": "Prix des carburants, Ministère de l'Économie (data.gouv.fr), Licence Ouverte 2.0",
    "es": "Geoportal de Gasolineras, MITECO",
    "pt": "DGEG, precoscombustiveis.dgeg.gov.pt",
    "at": "E-Control, Spritpreisrechner",
    "it": "Osservaprezzi carburanti, MIMIT, IODL 2.0",
}
