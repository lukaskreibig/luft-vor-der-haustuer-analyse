"""Lädt die Rohdaten für die Auswertung aus der Luftdaten-API des Umweltbundesamts.

Kein API-Schlüssel nötig, nur Standardbibliothek. Die Antworten werden unverändert
nach data/raw/ geschrieben, damit analyse.py reproduzierbar auf demselben Stand rechnet.

    python3 fetch.py

Ganz oder gar nicht: Erst wenn alle Antworten da und geprüft sind, ersetzt der Abruf den
alten Stand. Schlägt eine Anfrage endgültig fehl, bleibt data/raw/ unverändert.
"""

import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://luftdaten.umweltbundesamt.de/api/air-data/v4"
RAW = pathlib.Path(__file__).parent / "data" / "raw"

YEARS = range(2016, 2026)
COMPONENT_NO2 = 5
SCOPE_HOURLY = 2  # Ein-Stunden-Mittelwerte, daraus bildet die API das Jahresmittel

VERSUCHE = 6
PAUSE = 1.0  # Sekunden, verdoppelt sich nach jedem Fehlversuch


class AbrufFehler(RuntimeError):
    """Die Quelle hat keine brauchbare Antwort geliefert."""


def quellen(years=YEARS) -> dict[str, str]:
    """Dateiname -> Pfad der Anfrage."""
    jahr = max(years)
    zeitraum = f"&date_from={jahr}-01-01&date_to={jahr}-12-31&time_from=1&time_to=24"
    pfade = {
        # Stammdaten aller Messstellen, auch der stillgelegten.
        "stations-all.json": "/stations/json?lang=de",
        # Nur für den Vergleich im README: derselbe Endpunkt, zwei Werte für `use`.
        "meta-measure.json": f"/meta/json?use=measure&lang=de{zeitraum}",
        "meta-annualbalance.json": "/meta/json?use=annualbalance&lang=de",
    }
    for year in years:
        pfade[f"no2-{year}.json"] = (
            f"/annualbalances/json?component={COMPONENT_NO2}&scope={SCOPE_HOURLY}&year={year}&lang=de"
        )
    return pfade


def get(url: str, versuche: int = VERSUCHE, pause: float = PAUSE) -> bytes:
    """Holt eine Antwort. Wiederholt bei 410, 429, 5xx, Netzfehlern und Antworten ohne JSON."""
    grund = ""
    for versuch in range(versuche):
        if versuch:
            time.sleep(pause * 2 ** (versuch - 1))
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                body = response.read()
            json.loads(body)
            return body
        except urllib.error.HTTPError as error:
            error.close()
            grund = f"HTTP {error.code}"
            if error.code not in (410, 429) and error.code < 500:
                break
        except ValueError:
            # Die API meldet falsche Parameter mit Status 200 und Klartext.
            grund = f"kein JSON: {body[:120]!r}"
        except OSError as error:  # enthält URLError und Zeitüberschreitung
            grund = f"Netzfehler: {error}"
    raise AbrufFehler(f"{url}\n  {grund}")


def pruefen(name: str, inhalt: dict) -> int:
    """Lehnt leere Antworten und falsche Jahre ab. Gibt die Zahl der Einträge zurück."""
    if name.startswith("no2-"):
        jahr = name[4:8]
        if str(inhalt.get("request", {}).get("year")) != jahr:
            raise AbrufFehler(f"{name}: Antwort gehört nicht zum Jahr {jahr}")
    eintraege = inhalt.get("stations" if name.startswith("meta-") else "data")
    if not eintraege:
        raise AbrufFehler(f"{name}: Antwort enthält keine Einträge")
    return len(eintraege)


def fingerabdruck(inhalt: dict) -> str:
    """Prüfsumme ohne den Block `meta`. Der enthält die Abrufzeit und ändert sich jedes Mal."""
    kern = {k: v for k, v in inhalt.items() if k != "meta"}
    return hashlib.sha256(json.dumps(kern, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def jahreswerte(pfad: pathlib.Path) -> dict[str, float]:
    rows = json.loads(pfad.read_text(encoding="utf-8"))["data"]
    rows = rows.values() if isinstance(rows, dict) else rows
    return {row[0]: float(row[1]) for row in rows if row[1] not in (None, "")}


def abweichungen(alt: pathlib.Path, neu: pathlib.Path, years=YEARS) -> list[str]:
    """Was sich an den Jahresmitteln gegenüber dem vorhandenen Stand geändert hat."""
    zeilen = []
    for year in years:
        if not (alt / f"no2-{year}.json").exists():
            continue
        a, n = jahreswerte(alt / f"no2-{year}.json"), jahreswerte(neu / f"no2-{year}.json")
        for sid in sorted(a.keys() | n.keys(), key=int):
            if a.get(sid) != n.get(sid):
                zeilen.append(f"{year}, Station {sid}: {a.get(sid, 'fehlte')} -> {n.get(sid, 'fehlt jetzt')}")
    return zeilen


def abrufen(raw: pathlib.Path = RAW, base: str = BASE, years=YEARS, pause: float = PAUSE) -> list[str]:
    raw.parent.mkdir(parents=True, exist_ok=True)
    neu = pathlib.Path(tempfile.mkdtemp(prefix="abruf-", dir=raw.parent))
    try:
        manifest = {}
        for name, pfad in quellen(years).items():
            body = get(base + pfad, pause=pause)
            inhalt = json.loads(body)
            anzahl = pruefen(name, inhalt)
            (neu / name).write_bytes(body)
            manifest[name] = {
                "url": base + pfad,
                "abgerufen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "eintraege": anzahl,
                "sha256": hashlib.sha256(body).hexdigest(),
                "sha256_ohne_abrufzeit": fingerabdruck(inhalt),
            }
            print(f"{name:26} {anzahl:5} Einträge")
        (neu / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        geaendert = abweichungen(raw, neu, years)
        raw.mkdir(exist_ok=True)
        for datei in sorted(neu.iterdir()):
            datei.replace(raw / datei.name)
        return geaendert
    finally:
        shutil.rmtree(neu, ignore_errors=True)


def main() -> None:
    try:
        geaendert = abrufen()
    except AbrufFehler as fehler:
        sys.exit(f"\nAbgebrochen, data/raw/ ist unverändert.\n{fehler}")
    print(f"\nAbweichungen gegenüber dem vorigen Stand: {len(geaendert)}")
    for zeile in geaendert:
        print("  " + zeile)


if __name__ == "__main__":
    main()
