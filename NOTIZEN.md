# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 30.12.2026, Version 101

## Version 101
- ✅ erledigt: Zwei neue Strategien über zehn Sparten (Welt, Nasdaq 100, Schwellenländer, Immobilien, US-Staatsanleihen, Gold, Silber, Rohstoffe, Bitcoin, Ether): `mixa` = jede Sparte nur im Aufwärtstrend, `mixb` = nur die drei stärksten. Mit eigener Rechnung im Ehrlichkeits-Check (alle fünf Prüfungen, ab 2002) und Live-Mitschrift.
- Ergebnis zum Start: Beide fallen durch. Der kleinere Rückgang ist deutlich (25 bzw. 33 % statt 59 % beim All-World), der Vorsprung bei der Rendite ist nicht vom Zufall zu unterscheiden. Alle Sparten einfach halten (Krypto je 5 %, einmal im Jahr angeglichen) brachte 11,1 % im Jahr bei 41 % Rückgang, mehr als beide Regeln.
- Einzelaktien sind bewusst nicht dabei (heutige Großkonzerne würden den Rückblick schönen). Neun US-Branchen im Vorversuch: ohne Krypto schlechter.
- Fehlt eine der fünf zusätzlich geladenen Kursreihen, setzen beide Regeln in diesem Lauf aus; die Mitschrift holt die Tage im nächsten Lauf nach.

## Offen: Datenfehler beim Nasdaq-100-ETF (gefunden 30.12.2026, nicht behoben)
- `SXRV.DE` fällt bei Yahoo am 01.11.2010 von 112,19 auf 81,01 (−28 %) und bleibt dort, der Nasdaq bewegte sich an dem Tag kaum. Betroffen ist nur die Rangliste in Euro ab 2010, nicht der Ehrlichkeits-Check (Index ab 1987).
- Wirkung (nachgerechnet, aus 10.000 €): Nasdaq 100 halten 122.000 € statt etwa 167.000 €; „nach eigener 200-Tage-Linie“ 60.000 € statt etwa 48.000 €. „Zwei Stufen“ ist nicht betroffen, die beiden neuen Mischungen unter 1 %.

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
