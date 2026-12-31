"""Wertet die NO₂-Jahresmittel aus und schreibt die drei CSVs für die Grafiken.

    python3 analyse.py

Erzeugt in output/:
    csv-trend.csv    Überschreitungen je Jahr und Schwelle, 2016–2025
    csv-karte.csv    alle Messstellen 2025 mit Koordinaten
    csv-tabelle.csv  dieselben Messstellen als Nachschlagetabelle

Alle Zahlen, die in der Story stehen, werden am Ende ausgegeben — so lässt
sich jede Behauptung im Text gegen diesen Lauf prüfen.
"""

import csv
import json
import pathlib
import statistics

ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "output"

YEARS = list(range(2016, 2026))

# Jahresmittelwerte in µg/m³.
EU_HEUTE = 40  # Richtlinie 2008/50/EG, gilt bis Ende 2029
EU_2030 = 20  # Richtlinie (EU) 2024/2881, ab 1. Januar 2030
WHO = 10  # WHO Global Air Quality Guidelines 2021

TYP = {"Verkehr": "verkehrsnah", "Hintergrund": "Hintergrund", "Industrie": "industrienah"}

# Spaltenpositionen im Stationsdatensatz der API
S_CODE, S_NAME, S_CITY, S_LON, S_LAT, S_TYPE, S_PLZ = 1, 2, 3, 7, 8, 16, 19


def load_values(year: int) -> dict[str, float]:
    """Jahresmittel je Stations-ID; Stationen ohne gültigen Wert entfallen."""
    rows = json.loads((RAW / f"no2-{year}.json").read_text())["data"]
    if isinstance(rows, dict):
        rows = list(rows.values())
    out = {}
    for row in rows:
        if row[1] not in (None, ""):
            out[row[0]] = float(row[1])
    return out


def load_stations() -> dict[str, list]:
    raw = json.loads((RAW / "stations-all.json").read_text())
    return raw.get("data", raw)


def bewertung(value: float) -> str:
    if value > EU_HEUTE:
        return "über EU-Grenzwert"
    if value > EU_2030:
        return "über EU-Grenzwert ab 2030"
    if value > WHO:
        return "über WHO-Richtwert"
    return "WHO-Richtwert eingehalten"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    values = {year: load_values(year) for year in YEARS}
    stations = load_stations()

    # ── Trend: gezählt über ALLE meldenden Messstellen ──────────────
    with (OUT / "csv-trend.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Jahr", "EU 40", "EU 2030", "WHO 10"])
        for year in YEARS:
            v = list(values[year].values())
            writer.writerow([
                year,
                sum(1 for x in v if x > EU_HEUTE),
                sum(1 for x in v if x > EU_2030),
                sum(1 for x in v if x > WHO),
            ])

    # ── Karte und Tabelle: 2025, mit Standortangaben ────────────────
    rows = []
    for sid, value in values[2025].items():
        if sid not in stations:
            raise SystemExit(f"Messstelle {sid} hat einen Jahreswert, aber keine Stammdaten.")
        s = stations[sid]
        rows.append({
            "name": s[S_NAME], "city": s[S_CITY], "lat": s[S_LAT], "lon": s[S_LON],
            "typ": TYP.get(s[S_TYPE], s[S_TYPE]),
            "plz": s[S_PLZ] if len(s) > S_PLZ else "",
            "value": value,
        })
    rows.sort(key=lambda r: -r["value"])

    with (OUT / "csv-karte.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Messstelle", "Ort", "lat", "lon", "NO₂ 2025", "Bewertung", "Standort"])
        for r in rows:
            writer.writerow([r["name"], r["city"], r["lat"], r["lon"], r["value"],
                             bewertung(r["value"]), r["typ"]])

    with (OUT / "csv-tabelle.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["PLZ", "Ort", "Messstelle", "Standort", "NO₂ 2025", "Bewertung"])
        for r in sorted(rows, key=lambda r: (r["city"], -r["value"])):
            writer.writerow([r["plz"], r["city"], r["name"], r["typ"],
                             f"{r['value']:g}".replace(".", ","), bewertung(r["value"])])

    # ── Die Zahlen, die in der Story stehen ─────────────────────────
    v16, v25 = list(values[2016].values()), list(values[2025].values())
    print("\nZahlen aus der Story — gegen diesen Lauf prüfbar:")
    print(f"  2016: {sum(1 for x in v16 if x > EU_HEUTE)} von {len(v16)} über {EU_HEUTE} µg/m³")
    print(f"  2025: {sum(1 for x in v25 if x > EU_HEUTE)} über {EU_HEUTE} µg/m³")
    print(f"  2025: {sum(1 for x in v25 if x > EU_2030)} von {len(v25)} über {EU_2030} µg/m³")
    print(f"  2025: {sum(1 for x in v25 if x > WHO)} von {len(v25)} über {WHO} µg/m³")
    print(f"  2025: Median {statistics.median(v25):g} µg/m³")
    print("  Höchstwerte 2025: " + ", ".join(f"{r['city']} {r['value']:g}" for r in rows[:3]))
    print("  Niedrigste 2025: " + ", ".join(f"{r['city']} {r['value']:g}" for r in rows[-3:]))

    # ── Der Fallstrick in den Stammdaten (siehe README) ─────────────
    print("\nStammdaten: Wie viele Messstellen mit Jahreswert 2025 kennt der Endpunkt /meta?")
    for use in ("measure", "annualbalance"):
        meta = json.loads((RAW / f"meta-{use}.json").read_text(encoding="utf-8"))["stations"]
        drin = [x for s, x in values[2025].items() if s in meta]
        raus = {s: x for s, x in values[2025].items() if s not in meta}
        print(f"  use={use}: {len(drin)} von {len(values[2025])}")
        if raus:
            verkehr = sum(1 for s in raus if stations[s][S_TYPE] == "Verkehr")
            print(f"    es fehlen {len(raus)}, davon {100 * verkehr / len(raus):.0f} % verkehrsnah, "
                  f"Mittel {statistics.mean(raus.values()):.1f} gegenüber {statistics.mean(drin):.1f} µg/m³")
            print(f"    darunter {sum(1 for x in raus.values() if x > EU_2030)} der "
                  f"{sum(1 for x in v25 if x > EU_2030)} Messstellen über {EU_2030} µg/m³")
            print(f"    2016 blieben {sum(1 for s, x in values[2016].items() if s in meta and x > EU_HEUTE)} "
                  f"von {sum(1 for x in v16 if x > EU_HEUTE)} über {EU_HEUTE} µg/m³")


if __name__ == "__main__":
    main()
