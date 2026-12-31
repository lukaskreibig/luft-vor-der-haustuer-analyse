# Die Luft vor deiner Haustür — Auswertung

Daten, Code und Zwischenergebnisse zur Datenstory über Stickstoffdioxid an
deutschen Messstellen.

**Story:** https://lukaskreibig.dev/de/datenjournalismus/luft-vor-der-haustuer/
**Quelle:** [Luftdaten-API des Umweltbundesamts](https://luftqualitaet.api.bund.dev/), offen und ohne Schlüssel
**Stand der Daten:** 31. Dezember 2026, API v4 (genaue Abrufzeit und Prüfsumme je Datei: `data/raw/manifest.json`)

---

## Reproduzieren

```bash
python3 analyse.py    # rechnet auf den beiliegenden Rohdaten, ohne Netz
```

`analyse.py` schreibt die drei CSVs nach `output/` und druckt am Ende genau die Zahlen,
die im Text stehen. Wer die Story gegenlesen will, muss nichts nachrechnen, nur das
Skript laufen lassen und vergleichen.

```bash
python3 fetch.py                        # lädt die Rohdaten neu und zeigt jede Abweichung an
python3 -m unittest discover tests      # prüft den Abruf, ohne die echte API
```

Ein Neuabruf kann abweichen, weil das Umweltbundesamt Werte nachträgt. `fetch.py`
wiederholt fehlgeschlagene Anfragen und ersetzt die Rohdaten nur, wenn alle Antworten
vollständig sind.

---

## Der Fallstrick in dieser Quelle

Der Endpunkt `/meta` liefert je nach Parameter `use` verschiedene Messstellen. Wer die
Jahresmittel mit den Stammdaten für Stundenwerte verbindet, bekommt ein systematisch
verzerrtes Ergebnis.

| Abfrage (v4) | Messstellen mit NO₂-Jahreswert 2025 |
|---|---|
| `/meta/json?use=measure`, Zeitraum 2025 | 401 |
| `/meta/json?use=annualbalance` | **564** |
| `/stations/json` | **564** |

Die 163 Messstellen, die bei `use=measure` fehlen, sind keine Zufallsstichprobe:

|  | in `use=measure` | fehlend |
|---|---|---|
| Anteil verkehrsnah | 32 % | **92 %** |
| Mittelwert NO₂ 2025 | 15,2 µg/m³ | **25,6 µg/m³** |
| über dem Grenzwert ab 2030 | 93 | **144** |

**Der Grund:** Es sind Messstellen ohne Stundenwerte. Keine einzige der 163 hat am 12. und
13. Februar 2025 einen Stundenwert, von 15 zufällig gewählten enthaltenen Messstellen hatten in der
Stichprobe alle welche. Neben den automatischen Stationen gibt es Messungen mit nichtautomatischen
Verfahren, die erst in den [geprüften Jahresdaten](https://www.umweltbundesamt.de/system/files/medien/358/dokumente/luftqualitaet2024_endgueltige_auswertung.pdf)
dazukommen (Abschnitt 2.3.2). Stillgelegt sind die wenigsten: Nur 4 der 163 haben ein Enddatum. Ein
Beispiel für eine laufende Messstelle ist *Berlin Leipziger Straße 32*.

Ohne sie fehlten 144 der 237 Messstellen, die 2025 über dem Grenzwert ab 2030 lagen, und von
145 Überschreitungen im Jahr 2016 blieben 57. Diese Auswertung nutzt deshalb `/stations`.
`analyse.py` gibt den Vergleich bei jedem Lauf mit aus.

**Korrektur vom 31. Dezember 2026:** Bis dahin stand hier, `/meta` unterschlage diese Messstellen
grundsätzlich. Das war zu weit gefasst. Es gilt für `use=measure`, nicht für `use=annualbalance`. Die
damaligen Zahlen (405 von 563, API v3 ohne Zeitraum) lassen sich mit `data/archiv-v3/` nachvollziehen.
An den Ergebnissen der Auswertung ändert das nichts.

---

## Methode

- **Größe:** Stickstoffdioxid (NO₂), Jahresmittel, wie die API sie ausgibt
  (`component=5`, `scope=2`), einschließlich der Messstellen ohne Stundenwerte. Zeitraum 2016 bis 2025 — weiter zurück reicht die API nicht.
- **Grundgesamtheit:** alle Messstellen mit gültigem Jahresmittel. Die Zahl schwankt
  von Jahr zu Jahr (519 im Jahr 2016, 564 im Jahr 2025), weil Messstellen in Betrieb
  gehen, verlegt werden oder ausfallen. Zählungen sind deshalb immer mit dem
  Nenner des jeweiligen Jahres zu lesen.
- **Standorttypen:** verkehrsnah, Hintergrund, industrienah. Verkehrsnahe Messstellen
  sind konstruktionsbedingt höher belastet; ein Vergleich zwischen den Typen ist
  nicht aussagekräftig, deshalb wird der Typ überall mit ausgewiesen.
- **Postleitzahl:** bezeichnet den Standort der Messstelle, kein Einzugsgebiet.
  Zwischen einer verkehrsnahen Station und einer Seitenstraße wenige hundert Meter
  weiter liegen oft mehrere Mikrogramm.
- **Vorläufigkeit:** Die Werte des jüngsten Berichtsjahres können sich noch ändern.
  Endgültige Daten gibt es laut UBA ab Mitte des Folgejahres
  ([Luftqualität 2025, vorläufige Auswertung](https://www.umweltbundesamt.de/system/files/document/260210_UBA_HGP_Luftqualitaet_2025_barrierefrei.pdf), Abschnitt 2).
  Einzelne Messstellen kommen auch danach noch dazu.

## Schwellenwerte

| Wert | Grundlage |
|---|---|
| 40 µg/m³ | EU-Grenzwert, Richtlinie 2008/50/EG — gilt bis Ende 2029 |
| 20 µg/m³ | EU-Grenzwert, [Richtlinie (EU) 2024/2881](https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=OJ:L_202402881) — ab 1. Januar 2030 |
| 10 µg/m³ | [WHO Global Air Quality Guidelines 2021](https://www.who.int/publications/i/item/9789240034228) — Richtwert, keine Rechtsnorm |

## Verzeichnisse

```
fetch.py          Abruf der Rohdaten (API v4)
analyse.py        Auswertung und CSV-Export
tests/            Tests für den Abruf
data/raw/         unveränderte API-Antworten, manifest.json mit Abrufzeit und Prüfsumme
data/archiv-v3/   Antworten der alten API v3 vom 31. Dezember 2026
output/           die drei CSVs, aus denen die Grafiken entstehen
```

Das Umweltbundesamt schaltet die API v3 am 1. Februar 2027 ab. Vor dem Umstieg wurden alle
Jahresmittel von 2016 bis 2025 und alle 2.407 Stationsdatensätze aus v3 und v4 verglichen: keine
Abweichung. `data/archiv-v3/meta-measure-2026-08.json` ist die Antwort vom August 2026.

---

Auswertung und Text: Lukas Kreibig
