"""Rekenen met pompen: welke kaartvakken je nodig hebt en welke pomp in de straal het goedkoopst is.

Geen Home Assistant in dit bestand, zodat je het los kunt testen. Een vak is 0,3 bij 0,3 graad; een pomp is
`[breedte, lengte, naam, adres, plaats, diesel, benzine, lpg, land]` en een prijs is `[euro per liter, dagen oud]`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import math
from statistics import median

from .const import BRANDSTOFFEN, MAX_DAGEN

TEGEL = 0.3
KM_PER_GRAAD = 111.2


@dataclass(frozen=True)
class Prijs:
    """Eén prijs bij één pomp, met de afstand tot het midden van de straal."""

    prijs: float
    naam: str
    adres: str | None
    plaats: str | None
    breedte: float
    lengte: float
    afstand_km: float
    land: str | None
    dag: date | None  # de dag waarop de pomp deze prijs meldde


def afstand_km(b1: float, l1: float, b2: float, l2: float) -> float:
    """Hemelsbreed, over de bol."""
    p1, p2 = math.radians(b1), math.radians(b2)
    h = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(l2 - l1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


def tegels_rond(breedte: float, lengte: float, straal_km: float) -> list[str]:
    """De namen van alle vakken die de straal raakt."""
    db = straal_km / KM_PER_GRAAD
    # Op de poolkant van de cirkel zijn de meridianen het dichtst bij elkaar.
    smalst = max(0.05, math.cos(math.radians(min(89.0, abs(breedte) + db))))
    dl = straal_km / (KM_PER_GRAAD * smalst)

    def vak(waarde: float, nul: int) -> int:
        return math.floor((waarde + nul) / TEGEL)

    return [
        f"{rij}_{kolom}"
        for rij in range(vak(breedte - db, 90), vak(breedte + db, 90) + 1)
        for kolom in range(vak(lengte - dl, 180), vak(lengte + dl, 180) + 1)
    ]


def _dag(land: str | None, oud: int, dagen: dict[str, str]) -> date | None:
    try:
        return date.fromisoformat(dagen[land or ""]) - timedelta(days=oud)
    except KeyError, ValueError, TypeError:
        return None


def in_straal(
    rijen: list[list],
    breedte: float,
    lengte: float,
    straal_km: float,
    dagen: dict[str, str],
    vandaag: date,
) -> dict[str, list[Prijs]]:
    """Per brandstof de prijzen in de straal, goedkoopste eerst en bij gelijke prijs de dichtstbijzijnde."""
    uit: dict[str, list[Prijs]] = {b: [] for b in BRANDSTOFFEN}
    for rij in rijen:
        ver = afstand_km(breedte, lengte, rij[0], rij[1])
        if ver > straal_km:
            continue
        land = rij[8] if len(rij) > 8 else None
        for i, brandstof in enumerate(BRANDSTOFFEN):
            if not rij[5 + i]:
                continue
            prijs, oud = rij[5 + i]
            dag = _dag(land, oud, dagen)
            # Ligt de bron of de site stil, dan is een oude prijs geen prijs van nu.
            if dag is not None and (vandaag - dag).days > MAX_DAGEN:
                continue
            uit[brandstof].append(
                Prijs(
                    prijs,
                    rij[2],
                    rij[3],
                    rij[4],
                    rij[0],
                    rij[1],
                    round(ver, 1),
                    land,
                    dag,
                )
            )
    for lijst in uit.values():
        lijst.sort(key=lambda p: (p.prijs, p.afstand_km))
    return uit


def gewone_prijs(prijzen: list[Prijs]) -> float | None:
    """De middelste prijs: wat een gewone pomp in de buurt vraagt."""
    return round(median(p.prijs for p in prijzen), 3) if prijzen else None
