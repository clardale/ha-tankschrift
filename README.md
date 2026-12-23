# Tankschrift voor Home Assistant

Brandstofprijzen in Home Assistant, gratis, **zonder account bij ons en zonder sleutel**. De gegevens komen van
[tankschrift.nl](https://tankschrift.nl/home-assistant.html). *([English below](#english))*

![Een dashboard met de goedkoopste diesel en benzine rond Nice en de Nederlandse dieselprijs](docs/dashboard.png)

Je kiest wat je wilt volgen:

| Keuze | Wat je krijgt | Waar |
|---|---|---|
| **Een vaste plek** | de goedkoopste pomp en de gewone prijs binnen 1 tot 25 km | Frankrijk, Spanje, Portugal, Oostenrijk, Italië |
| **Je camper, auto of telefoon** | hetzelfde, maar het schuift mee als het apparaat beweegt | idem |
| **Een land** | de landprijs en het verschil met een week eerder | alle 27 EU-landen, ook Nederland en België |

**Losse pompen in Nederland en België zitten er niet in.** Die landen hebben geen openbare lijst met prijzen per
pomp. Voor Nederland geven we het daggemiddelde van het CBS (elke week bijgewerkt), voor België de officiële
maximumprijs per dag, voor de andere landen het weekgemiddelde van de Europese Commissie.

## Installeren

[![Open je Home Assistant en voeg deze repository toe aan de Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=clardale&repository=ha-tankschrift&category=integration)

1. Druk op de knop hierboven. Of ga naar *Instellingen*, *Marketplace*, *Via link toevoegen* en plak
   `https://github.com/clardale/ha-tankschrift`. Druk op *Toevoegen*. De eerste keer vraagt Home
   Assistant je akkoord op de risico's, en om GitHub te koppelen; daar heb je een gratis GitHub-account voor nodig. Druk na het koppelen nog een keer op de knop.
2. Kies *Installeren*. Vraagt Home Assistant daarna om een herstart, doe die dan eerst.
3. *Instellingen*, *Apparaten en diensten*, *Integratie toevoegen*, *Tankschrift*.

De Marketplace zit in Home Assistant sinds versie 2026.11. Op een oudere versie gaat het via [HACS](https://hacs.xyz), met
dezelfde knop. Met de hand kan ook: kopieer `custom_components/tankschrift` naar de map `custom_components` in je
configuratiemap en start Home Assistant opnieuw.

## Sensoren

Bij een plek of apparaat, voor diesel, benzine 95 en lpg:

- **Goedkoopste**: de laagste prijs in de straal. Attributen: `pomp`, `adres`, `plaats`, `afstand_km`, `dag` (wanneer
  de pomp de prijs meldde), `route` (link naar Google Maps), `gewone_prijs`, `goedkoopste_vijf`, en `latitude` en `longitude`, zodat
  de pomp op een kaart kan.
- **Gewone prijs**: de middelste prijs van alle pompen in de straal, met `pompen` (het aantal).

Bij een land: de prijs, met `dag`, `week_eerder`, `verschil_week` en `soort_prijs`.

De site ververst de prijzen twee keer per dag; de integratie kijkt elke drie uur. Een prijs van meer dan een week oud
tonen we niet: de sensor is dan *onbekend*. De prijs aan de pomp geldt altijd.

## Het kaartje

Sinds 0.2.0 zit er een kaartje bij: de vijf goedkoopste pompen met prijs, adres, afstand en de dag van de prijs. Tik op
een pomp voor de route. Voeg op je dashboard een kaart toe en zoek op *Tankschrift*, of in yaml:

```yaml
type: custom:tankschrift-card
entity: sensor.tankschrift_nice_goedkoopste_diesel
title: Diesel rond Nice # mag weg
rows: 5 # 1 tot en met 5, mag weg
```

Het kaartje laadt vanzelf mee; je hoeft geen bron toe te voegen. Zie je het na een update niet, ververs dan je browser.

## Een bericht als de diesel zakt

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.tankschrift_nice_goedkoopste_diesel
    below: 1.80
actions:
  - action: notify.mobile_app_mijn_telefoon
    data:
      title: "Diesel onder € 1,80 in Nice"
      message: >
        {{ state_attr('sensor.tankschrift_nice_goedkoopste_diesel', 'pomp') }},
        {{ state_attr('sensor.tankschrift_nice_goedkoopste_diesel', 'adres') }}
```

De namen van de sensoren volgen de taal van je Home Assistant.

## Privacy

Home Assistant vraagt bij tankschrift.nl alleen de kaartvakken op waarin je zoekt, elk ruim 20 km breed. De afstand
tot de pompen rekent hij zelf uit. Je precieze plek verlaat je huis niet.

## English

Fuel prices in Home Assistant, free, no account with us and no API key. Follow the cheapest station around a **fixed place** or
around **your camper, car or phone** (France, Spain, Portugal, Austria, Italy), or the **price of a country** (all 27
EU countries, with the change since last week). Individual stations in the Netherlands and Belgium are not available:
those countries publish no open list of prices per station. There are no prices for the United Kingdom, and no individual
stations in Germany. More: [fuel prices in Home Assistant](https://tankschrift.nl/en/fuel-prices-home-assistant.html).

![A dashboard with the five cheapest stations around Nice and prices for Ireland, France and Luxembourg](docs/dashboard-en.png)

Since 0.2.0 there is a dashboard card with the five cheapest stations. Add a card and search for *Tankschrift*, or:

```yaml
type: custom:tankschrift-card
entity: sensor.tankschrift_nice_cheapest_diesel
```

Use the button above, or go to *Settings*, *Marketplace*, *Add from link* and paste the address of this repository (Home
Assistant 2026.11 or newer asks you to connect GitHub first; older versions use HACS). Then add *Tankschrift* under *Devices & services*. The interface is available in English,
German and Dutch. Attribute names are in Dutch: `pomp` is the station, `adres` the address, `dag` the day the price
was reported.

## Bronnen

Frankrijk: Prix des carburants, Ministère de l'Économie (data.gouv.fr), Licence Ouverte 2.0. Spanje: Geoportal de
Gasolineras, MITECO. Portugal: DGEG. Oostenrijk: E-Control. Italië: Osservaprezzi carburanti, MIMIT, IODL 2.0.
Nederland: CBS StatLine 80416ned. België: Statbel. Overige landen: Weekly Oil Bulletin, Europese Commissie. Geen van
deze instanties heeft deze integratie goedgekeurd of aanbevolen.

## Ontwikkelen

```bash
uv venv --python 3.14 && uv pip install pytest-homeassistant-custom-component ruff
grep -v '^#' .venv/lib/python3.14/site-packages/homeassistant/package_constraints.txt > /tmp/c.txt
uv pip install -c /tmp/c.txt habluetooth
.venv/bin/python -m pytest -q
```

Onderhouden door [Clardale](https://clardale.com), het bedrijf achter tankschrift.nl. Fout of idee:
[issues](https://github.com/clardale/ha-tankschrift/issues). Licentie: MIT.
