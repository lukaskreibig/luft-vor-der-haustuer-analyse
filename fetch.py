"""Lädt die Rohdaten für die Auswertung aus der Luftdaten-API des Umweltbundesamts.

Kein API-Schlüssel nötig. Die Antworten werden unverändert nach data/raw/
geschrieben, damit analyse.py reproduzierbar auf demselben Stand rechnet.

    python3 fetch.py
"""

import json
import pathlib
import urllib.request

BASE = "https://luftdaten.umweltbundesamt.de/api/air-data/v3"
RAW = pathlib.Path(__file__).parent / "data" / "raw"

YEARS = range(2016, 2026)
COMPONENT_NO2 = 5
SCOPE_HOURLY = 2  # Ein-Stunden-Mittelwerte, daraus bildet die API das Jahresmittel


def get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)

    # Stammdaten. WICHTIG: /stations, nicht /meta — siehe README.
    stations = get("/stations/json?lang=de")
    (RAW / "stations-all.json").write_text(json.dumps(stations, ensure_ascii=False))
    print(f"stations-all.json  {len(stations.get('data', stations))} Messstellen")

    for year in YEARS:
        data = get(
            f"/annualbalances/json?component={COMPONENT_NO2}"
            f"&scope={SCOPE_HOURLY}&year={year}&lang=de"
        )
        (RAW / f"no2-{year}.json").write_text(json.dumps(data, ensure_ascii=False))
        rows = data["data"]
        print(f"no2-{year}.json    {len(rows)} Jahresmittel")


if __name__ == "__main__":
    main()
