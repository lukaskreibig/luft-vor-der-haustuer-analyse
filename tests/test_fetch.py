"""Prüft den Abruf gegen einen echten kleinen HTTP-Server, der das Verhalten der UBA-API nachstellt.

    python3 -m unittest discover tests
"""

import contextlib
import http.server
import io
import json
import pathlib
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import fetch  # noqa: E402


class Quelle:
    """Antwortet je Pfad nach Drehbuch, danach dauerhaft mit der letzten Antwort."""

    def __init__(self):
        self.drehbuch, self.anfragen = {}, []
        quelle = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                quelle.anfragen.append(self.path)
                schluessel = next((k for k in quelle.drehbuch if k in self.path), None)
                folge = quelle.drehbuch.get(schluessel) or [(404, "")]
                status, body = folge.pop(0) if len(folge) > 1 else folge[0]
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def ende(self):
        self.server.shutdown()
        self.server.server_close()


def jahr(year, werte):
    return json.dumps({"request": {"year": str(year)}, "data": [[s, str(v), "0"] for s, v in werte.items()]})


class AbrufTest(unittest.TestCase):
    def setUp(self):
        self.quelle = Quelle()
        self.addCleanup(self.quelle.ende)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = pathlib.Path(tmp.name) / "raw"
        self.quelle.drehbuch = {
            "/stations/": [(200, json.dumps({"data": {"1": ["1"]}}))],
            "/meta/": [(200, json.dumps({"stations": {"1": ["1"]}}))],
            "year=2024": [(200, jahr(2024, {"1": 20}))],
            "year=2025": [(200, jahr(2025, {"1": 18}))],
        }

    def lauf(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return fetch.abrufen(self.raw, self.quelle.base, range(2024, 2026), pause=0.001)

    def test_wiederholt_bei_410_und_schreibt_dann(self):
        self.quelle.drehbuch["year=2025"] = [(410, ""), (410, ""), (503, ""), (200, jahr(2025, {"1": 18}))]
        self.lauf()
        self.assertEqual(sum("year=2025" in a for a in self.quelle.anfragen), 4)
        self.assertEqual(fetch.jahreswerte(self.raw / "no2-2025.json"), {"1": 18.0})

    def test_scheitert_laut_und_laesst_alten_stand_stehen(self):
        self.lauf()
        vorher = {p.name: p.read_bytes() for p in self.raw.iterdir()}
        self.quelle.drehbuch["year=2024"] = [(200, jahr(2024, {"1": 99}))]
        self.quelle.drehbuch["year=2025"] = [(410, "")]
        self.quelle.anfragen.clear()
        with self.assertRaisesRegex(fetch.AbrufFehler, "HTTP 410"):
            self.lauf()
        self.assertEqual(sum("year=2025" in a for a in self.quelle.anfragen), fetch.VERSUCHE)
        self.assertEqual({p.name: p.read_bytes() for p in self.raw.iterdir()}, vorher)
        self.assertEqual([p.name for p in self.raw.parent.iterdir()], ["raw"], "Reste des Abrufs")

    def test_404_wird_nicht_wiederholt(self):
        self.quelle.drehbuch["year=2025"] = [(404, "")]
        with self.assertRaisesRegex(fetch.AbrufFehler, "HTTP 404"):
            self.lauf()
        self.assertEqual(sum("year=2025" in a for a in self.quelle.anfragen), 1)

    def test_klartext_mit_status_200_ist_ein_fehler(self):
        self.quelle.drehbuch["/meta/"] = [(200, "Please provide parameter date_from and date_to!")]
        with self.assertRaisesRegex(fetch.AbrufFehler, "Please provide parameter"):
            self.lauf()

    def test_leeres_oder_falsches_jahr_wird_abgelehnt(self):
        for antwort in (jahr(2025, {}), jahr(2023, {"1": 5})):
            with self.subTest(antwort=antwort):
                self.quelle.drehbuch["year=2025"] = [(200, antwort)]
                with self.assertRaises(fetch.AbrufFehler):
                    self.lauf()
                self.assertFalse(self.raw.exists())

    def test_meldet_abweichungen_zum_vorigen_stand(self):
        self.assertEqual(self.lauf(), [])
        self.quelle.drehbuch["year=2025"] = [(200, jahr(2025, {"1": 18, "2": 15}))]
        self.assertEqual(self.lauf(), ["2025, Station 2: fehlte -> 15.0"])

    def test_fingerabdruck_ignoriert_nur_die_abrufzeit(self):
        a = {"data": [["1", "5"]], "meta": {"cachedAt": "gestern"}}
        self.assertEqual(fetch.fingerabdruck(a), fetch.fingerabdruck(a | {"meta": {"cachedAt": "heute"}}))
        self.assertNotEqual(fetch.fingerabdruck(a), fetch.fingerabdruck(a | {"data": [["1", "6"]]}))


if __name__ == "__main__":
    unittest.main()
