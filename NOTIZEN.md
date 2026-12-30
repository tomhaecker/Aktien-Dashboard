# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 30.12.2026, Version 100

## Version 100
- ✅ erledigt: Das Kursarchiv holt einzelne fehlende Werte der letzten 4 Wochen bei Yahoo nach. Vorhandene Dateien bleiben unverändert, Nachgeholtes liegt daneben (`m1/JJJJ/MM/JJJJ-MM-TT-nachtrag.csv.gz`). **Beim Auswerten eines Tages immer alle Dateien `JJJJ-MM-TT*.csv.gz` lesen.** Ergebnis in `kurse:m1/status.json` unter `nachtrag` (`leer` = an dem Tag nicht gehandelt).

## Version 99
- ✅ erledigt: Preisalarme (Knopf „🔔 Preisalarm“ auf der Seite jedes Werts, Liste unter „Mehr“). Geprüft und verschickt wird in der Dauerschleife von Krypto 157, Kurse von Yahoo.

## Version 98
- ✅ erledigt: Scalable- und Trade-Republic-Datei ersetzen Handeinträge in ihrem Zeitraum (Vorschau mit Haken, Bestätigung). Verkäufe verbrauchen zuerst Stücke beim selben Anbieter.
- ✅ erledigt: Höhe-Zoom am Handy (zwei Finger übereinander), gemeinsamer Teil und Abgleich wortgleich mit Finanzen 61 und Krypto 156.
- ✅ erledigt in Krypto 156 und Finanzen: `cot`-Schalter, neue `kurse.yml`, Kursarchiv-Anzeige, `laeuft`/`fertig`, `hyperliquid.yml` ohne `-l`.
- Offen: Das Einlesen ist nur mit nachgebauten Dateien getestet, noch nicht mit echten.

## Speicherplatz
- Ab Version 95: US-Minutenkurse (`a1m`) und Minutenkurse aller Werte (`m1`) ziehen ins öffentliche Repo `Aktien-Kurse` (Secret `DATEN_KEY`). Im Zweig `kurse` bleiben die 5-Minuten-Fassung für den Chart, Tageskurse, Vorgeschichte und Sammlung.
- Nach dem Umzug: `Aktien-Kurse` etwa 765 MB, dazu rund 365 MB im Jahr. `Aktien-Kurse-2027` ist angelegt: Die Minutenkurse 2027 gehen von selbst dorthin.
- `aktien-daten-JJJJ` aus Version 94 entfällt.
- GitHub gibt den alten Platz erst frei, wenn es selbst aufräumt. Die App zählt nur, was im aktuellen Stand liegt.

## Auswertung
- Paket 3 vom 28.12.2026 (Version 94) angesehen: 0 von 56 Strategien bestehen den Ehrlichkeits-Check, 15 knapp, 41 durchgefallen. Alle COT-Regeln durchgefallen. Gegenprobe „datasets“ in Ordnung.
- Ab Version 96 nutzt das Crash-Barometer das veröffentlichte Shiller-KGV aus „datasets“ statt der Schätzung ab 2023. Die Strategien rechnen unverändert mit ihrer eigenen Reihe.
- Ab Version 97: „Langer Vergleich mit dem All-World“ ab 1989 unter den Strategien und in Paket 3 (Weltindex MSCI ACWI, Dividenden geschätzt).
