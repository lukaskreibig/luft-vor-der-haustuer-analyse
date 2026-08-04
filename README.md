# Die Luft vor deiner Haustür — Auswertung

Daten, Code und Zwischenergebnisse zur Datenstory über Stickstoffdioxid an
deutschen Messstellen.

**Story:** https://lukaskreibig.dev/de/datenjournalismus/luft-vor-der-haustuer/
**Quelle:** [Luftdaten-API des Umweltbundesamts](https://luftqualitaet.api.bund.dev/), offen und ohne Schlüssel
**Stand der Daten:** August 2026

---

## Reproduzieren

```bash
python3 fetch.py      # lädt die Rohdaten nach data/raw/ (nur Standardbibliothek)
python3 analyse.py    # schreibt die drei CSVs nach output/ und gibt alle Story-Zahlen aus
```

`analyse.py` druckt am Ende genau die Zahlen, die im Text stehen. Wer die Story
gegenlesen will, muss nichts nachrechnen — nur das Skript laufen lassen und
vergleichen.

---

## Der Fallstrick in dieser Quelle

Die API bietet zwei Endpunkte mit Stationsstammdaten. Wer den bequemeren nimmt,
bekommt ein systematisch verzerrtes Ergebnis.

| Endpunkt | Messstellen mit NO₂-Wert 2025 |
|---|---|
| `/v3/meta/json?use=measure` | 405 |
| `/v3/stations/json` | **563** |

Die 158 Messstellen, die in `/meta` fehlen, sind **keine Zufallsstichprobe**:

|  | in `/meta` | fehlend |
|---|---|---|
| Anteil verkehrsnah | 32 % | **92 %** |
| Mittelwert NO₂ 2025 | 15,3 µg/m³ | **25,7 µg/m³** |
| über dem 2030er-Grenzwert | 97 | **140** |

Eine Auswertung auf `/meta` **unterschlägt 140 der 237 Messstellen**, die den ab
2030 geltenden Grenzwert reißen, und halbiert die Ausgangslage von 2016
(68 statt 145 Überschreitungen). Die betroffenen Stationen sind nicht etwa
stillgelegt — darunter ist zum Beispiel *Berlin Leipziger Straße 32*, eine aktive
verkehrsnahe Messstelle in der Innenstadt.

**Diese Auswertung nutzt deshalb durchgängig `/stations`.** `analyse.py` gibt den
Vergleich am Ende jedes Laufs mit aus, damit der Effekt nachprüfbar bleibt.

---

## Methode

- **Größe:** Stickstoffdioxid (NO₂), Jahresmittel, gebildet aus Ein-Stunden-Mittelwerten
  (`component=5`, `scope=2`). Zeitraum 2016 bis 2025 — weiter zurück reicht die API nicht.
- **Grundgesamtheit:** alle Messstellen mit gültigem Jahresmittel. Die Zahl schwankt
  von Jahr zu Jahr (519 im Jahr 2016, 563 im Jahr 2025), weil Messstellen in Betrieb
  gehen, verlegt werden oder ausfallen. Zählungen sind deshalb immer mit dem
  Nenner des jeweiligen Jahres zu lesen.
- **Standorttypen:** verkehrsnah, Hintergrund, industrienah. Verkehrsnahe Messstellen
  sind konstruktionsbedingt höher belastet; ein Vergleich zwischen den Typen ist
  nicht aussagekräftig, deshalb wird der Typ überall mit ausgewiesen.
- **Postleitzahl:** bezeichnet den Standort der Messstelle, kein Einzugsgebiet.
  Zwischen einer verkehrsnahen Station und einer Seitenstraße wenige hundert Meter
  weiter liegen oft mehrere Mikrogramm.
- **Vorläufigkeit:** Die Werte des jüngsten Berichtsjahres können sich noch ändern.
  Endgültig geprüfte Daten veröffentlicht das UBA im Juni des Folgejahres.

## Schwellenwerte

| Wert | Grundlage |
|---|---|
| 40 µg/m³ | EU-Grenzwert, Richtlinie 2008/50/EG — gilt bis Ende 2029 |
| 20 µg/m³ | EU-Grenzwert, [Richtlinie (EU) 2024/2881](https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=OJ:L_202402881) — ab 1. Januar 2030 |
| 10 µg/m³ | [WHO Global Air Quality Guidelines 2021](https://www.who.int/publications/i/item/9789240034228) — Richtwert, keine Rechtsnorm |

## Verzeichnisse

```
fetch.py          Abruf der Rohdaten
analyse.py        Auswertung und CSV-Export
data/raw/         unveränderte API-Antworten
output/           die drei CSVs, aus denen die Grafiken entstehen
```

`data/raw/uba-meta.json` ist die Antwort des `/meta`-Endpunkts. Sie wird für die
Auswertung nicht gebraucht und liegt nur bei, damit der oben beschriebene
Vergleich nachvollziehbar bleibt.

---

Auswertung und Text: Lukas Kreibig
