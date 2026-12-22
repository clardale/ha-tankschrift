from datetime import date

import pytest

from custom_components.tankschrift.pompen import (
    TEGEL,
    afstand_km,
    gewone_prijs,
    in_straal,
    tegels_rond,
)

DAGEN = {"fr": "2026-12-21"}
VANDAAG = date(2026, 12, 22)


def pomp(b, lg, diesel=None, benzine=None, lpg=None, land="fr", naam="Total"):
    return [b, lg, naam, "Rue 1", "Nice", diesel, benzine, lpg, land]


def test_afstand_parijs_lyon():
    assert afstand_km(48.8566, 2.3522, 45.7640, 4.8357) == pytest.approx(392, abs=2)


@pytest.mark.parametrize("plek", [(43.7, 7.26), (36.01, -5.6), (48.0, 0.01), (47.99, -0.01)])
@pytest.mark.parametrize("straal", [1, 10, 25])
def test_elk_punt_op_de_cirkel_ligt_in_een_opgehaald_vak(plek, straal):
    import math

    namen = set(tegels_rond(*plek, straal))
    for graad in range(0, 360, 3):
        h = math.radians(graad)
        b = plek[0] + straal / 111.2 * math.cos(h)
        lg = plek[1] + straal / 111.2 * math.sin(h) / math.cos(math.radians(b))
        vak = f"{math.floor((b + 90) / TEGEL)}_{math.floor((lg + 180) / TEGEL)}"
        assert vak in namen
    assert len(namen) <= 20


def test_goedkoopste_eerst_en_bij_gelijke_prijs_de_dichtste():
    rijen = [
        pomp(43.75, 7.26, [1.60, 0], naam="Ver"),
        pomp(43.71, 7.26, [1.60, 1], naam="Dichtbij"),
        pomp(43.70, 7.26, [1.70, 0], naam="Duur"),
        pomp(44.50, 7.26, [1.10, 0], naam="Buiten de straal"),
    ]
    uit = in_straal(rijen, 43.70, 7.26, 10, DAGEN, VANDAAG)
    assert [p.naam for p in uit["diesel"]] == ["Dichtbij", "Ver", "Duur"]
    assert uit["diesel"][0].dag == date(2026, 12, 20)
    assert uit["benzine"] == [] and uit["lpg"] == []
    assert gewone_prijs(uit["diesel"]) == 1.60
    assert gewone_prijs([]) is None


def test_ligt_de_bron_stil_dan_geen_oude_prijs():
    rijen = [pomp(43.70, 7.26, [1.60, 3])]
    assert in_straal(rijen, 43.7, 7.26, 5, {"fr": "2026-12-18"}, VANDAAG)["diesel"]
    assert not in_straal(rijen, 43.7, 7.26, 5, {"fr": "2026-12-17"}, VANDAAG)["diesel"]


def test_oud_vak_zonder_land_werkt_nog():
    rij = pomp(43.70, 7.26, [1.60, 0])[:8]
    (p,) = in_straal([rij], 43.7, 7.26, 5, DAGEN, VANDAAG)["diesel"]
    assert p.land is None and p.dag is None
