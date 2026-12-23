/* Tankschrift: een kaartje met de goedkoopste vijf pompen, voor elk dashboard van Home Assistant.
   Leest alleen de sensor "Goedkoopste ..." en haalt zelf niets op. Namen van pompen komen van buiten: altijd
   via textContent, nooit als html. */

const TEKST = {
  en: {
    naam: "Tankschrift: cheapest stations",
    uitleg: "The five cheapest stations around your place or device, with the route.",
    kies: "Choose a Tankschrift sensor called “Cheapest …”.",
    leeg: "No recent price in this circle.",
    weg: "This sensor is unavailable.",
    gewoon: "Typical price nearby",
    minder: "The cheapest saves you {b} on 50 litres.",
    route: "Route to",
    entity: "Sensor",
    title: "Title (optional)",
    rows: "Number of stations",
  },
  nl: {
    naam: "Tankschrift: goedkoopste pompen",
    uitleg: "De vijf goedkoopste pompen rond je plek of apparaat, met de route.",
    kies: "Kies een sensor van Tankschrift die “Goedkoopste …” heet.",
    leeg: "Geen recente prijs in deze cirkel.",
    weg: "Deze sensor is niet beschikbaar.",
    gewoon: "Gewone prijs in de buurt",
    minder: "De goedkoopste scheelt {b} op 50 liter.",
    route: "Route naar",
    entity: "Sensor",
    title: "Titel (mag leeg)",
    rows: "Aantal pompen",
  },
  de: {
    naam: "Tankschrift: günstigste Tankstellen",
    uitleg: "Die fünf günstigsten Tankstellen rund um deinen Ort oder dein Gerät, mit Route.",
    kies: "Wähle einen Tankschrift-Sensor mit dem Namen „Günstigster …“.",
    leeg: "Kein aktueller Preis in diesem Umkreis.",
    weg: "Dieser Sensor ist nicht verfügbar.",
    gewoon: "Üblicher Preis in der Nähe",
    minder: "Die günstigste spart dir {b} bei 50 Litern.",
    route: "Route zu",
    entity: "Sensor",
    title: "Titel (optional)",
    rows: "Anzahl der Tankstellen",
  },
};

const STIJL = `
  :host { display: block; height: 100%; }
  ha-card { height: 100%; box-sizing: border-box; overflow: hidden; padding: 12px 0; }
  button.kop { all: unset; box-sizing: border-box; display: block; width: 100%; padding: 0 16px 8px; cursor: pointer;
    font-size: var(--ha-font-size-l, 16px); font-weight: var(--ha-font-weight-medium, 500);
    color: var(--primary-text-color); overflow-wrap: anywhere; }
  ol { list-style: none; margin: 0; padding: 0; }
  a, .rij { display: flex; align-items: center; gap: 12px; min-height: 48px; box-sizing: border-box; padding: 6px 16px;
    color: inherit; text-decoration: none; }
  a:hover { background: var(--secondary-background-color); }
  a:focus-visible, button.kop:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .prijs { flex: none; font-variant-numeric: tabular-nums; font-weight: var(--ha-font-weight-medium, 500); }
  li:first-child .prijs { font-weight: var(--ha-font-weight-bold, 700); }
  .waar { flex: 1; min-width: 0; }
  .waar b { display: block; font-weight: inherit; overflow-wrap: anywhere; }
  .klein, .voet, .leeg { color: var(--secondary-text-color); font-size: var(--ha-font-size-s, 12px); line-height: 1.4; }
  .km { flex: none; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  .voet, .leeg { margin: 0; padding: 8px 16px 0; }
  .leeg { font-size: inherit; }
`;

const taalVan = (hass) => hass?.locale?.language || hass?.language || "en";
const tekstVan = (taal) => TEKST[taal.slice(0, 2)] || TEKST.en;

function maak(soort, klasse, tekst) {
  const el = document.createElement(soort);
  if (klasse) el.className = klasse;
  if (tekst != null) el.textContent = tekst;
  return el;
}

/** "vandaag", "gisteren", "3 dagen geleden": de dag waarop de pomp de prijs meldde. */
function dagTekst(dag, taal) {
  const [j, m, d] = String(dag).split("-").map(Number);
  if (!d) return "";
  const nu = new Date();
  const vandaag = Date.UTC(nu.getFullYear(), nu.getMonth(), nu.getDate());
  const oud = Math.round((Date.UTC(j, m - 1, d) - vandaag) / 864e5);
  return new Intl.RelativeTimeFormat(taal, { numeric: "auto" }).format(Math.min(0, oud), "day");
}

class TankschriftCard extends HTMLElement {
  setConfig(config) {
    if (!config) throw new Error("Invalid configuration");
    this._config = config;
    this._vorige = undefined;
    this._teken();
  }

  set hass(hass) {
    this._hass = hass;
    this._teken();
  }

  _teken() {
    const hass = this._hass;
    if (!hass || !this._config) return;
    const taal = taalVan(hass);
    const staat = hass.states[this._config.entity];
    // Elke verandering in huis geeft een nieuwe hass; teken alleen als deze sensor, de taal of de dag anders is.
    const sleutel = [staat, taal, new Date().toDateString()];
    if (this._vorige && sleutel.every((x, i) => x === this._vorige[i])) return;
    this._vorige = sleutel;

    const t = tekstVan(taal);
    const wortel = this.shadowRoot || this.attachShadow({ mode: "open" });
    const kaart = document.createElement("ha-card");
    wortel.replaceChildren(maak("style", "", STIJL), kaart);

    const pompen = staat?.attributes?.goedkoopste_vijf;
    const naam = staat?.attributes?.friendly_name?.replace(/^Tankschrift\s+/, "");
    const titel = this._config.title || naam;
    if (titel) {
      const kop = maak("button", "kop", titel);
      kop.type = "button";
      kop.addEventListener("click", () => this._meer());
      kaart.append(kop);
    }
    if (!Array.isArray(pompen) || !pompen.length) {
      const melding = { unavailable: t.weg, unknown: t.leeg }[staat?.state] || t.kies;
      kaart.append(maak("p", "leeg", melding));
      return;
    }

    const euro = (x, cijfers) =>
      new Intl.NumberFormat(taal, {
        style: "currency",
        currency: "EUR",
        minimumFractionDigits: cijfers,
        maximumFractionDigits: cijfers,
      }).format(x);
    const km = new Intl.NumberFormat(taal, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    const lijst = maak("ol");
    for (const p of pompen.slice(0, Number(this._config.rows) || 5)) {
      const metPlek = Number.isFinite(p.latitude) && Number.isFinite(p.longitude);
      const rij = maak(metPlek ? "a" : "div", metPlek ? "" : "rij");
      if (metPlek) {
        rij.href = `https://www.google.com/maps/dir/?api=1&destination=${p.latitude},${p.longitude}`;
        rij.target = "_blank";
        rij.rel = "noopener noreferrer";
        rij.title = `${t.route} ${p.pomp}`;
      }
      const klein = [p.adres, p.plaats, p.dag && dagTekst(p.dag, taal)].filter(Boolean).join(" · ");
      const waar = maak("span", "waar");
      waar.append(maak("b", "", p.pomp), maak("span", "klein", klein));
      rij.append(
        maak("span", "prijs", euro(p.prijs, 3)),
        waar,
        maak("span", "km", `${km.format(p.afstand_km)} km`),
      );
      const li = maak("li");
      li.append(rij);
      lijst.append(li);
    }
    kaart.append(lijst);

    const gewoon = staat.attributes.gewone_prijs;
    if (Number.isFinite(gewoon)) {
      const scheelt = (gewoon - pompen[0].prijs) * 50;
      const zin = scheelt >= 0.5 ? ` ${t.minder.replace("{b}", euro(scheelt, 2))}` : "";
      kaart.append(maak("p", "voet", `${t.gewoon}: ${euro(gewoon, 3)}.${zin}`));
    }
  }

  _meer() {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId: this._config.entity },
      }),
    );
  }

  getCardSize() {
    return 2 + (Number(this._config?.rows) || 5);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  static getStubConfig(hass) {
    const id = Object.keys(hass.states).find((i) => hass.states[i].attributes.goedkoopste_vijf);
    return { entity: id || "" };
  }

  static getConfigForm() {
    const t = tekstVan(taalVan(document.querySelector("home-assistant")?.hass));
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: { entity: { filter: { integration: "tankschrift", domain: "sensor" } } },
        },
        { name: "title", selector: { text: {} } },
        { name: "rows", default: 5, selector: { number: { min: 1, max: 5, mode: "slider" } } },
      ],
      computeLabel: (veld) => t[veld.name],
    };
  }
}

if (!customElements.get("tankschrift-card")) {
  customElements.define("tankschrift-card", TankschriftCard);
  const t = tekstVan(navigator.language || "en");
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "tankschrift-card",
    name: t.naam,
    description: t.uitleg,
    preview: true,
    documentationURL: "https://tankschrift.nl/home-assistant.html",
  });
}
