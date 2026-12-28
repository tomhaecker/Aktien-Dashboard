# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 28.12.2026, Version 97

## Beim nächsten Update in Krypto und Finanzen
- Meldungs-Schalter `cot` in die gemeinsame Schalterliste (`NT`, Gruppe Aktien) genauso eintragen, Standard aus.
- Korrigierte Steuerdatei `kurse.yml` und die gleiche Konstante `KURSE_YML` übernehmen (Liste ohne Dateigrößen). Bis dahin dort nicht „Kursarchiv → Einrichten“ drücken, sonst kommt die alte, hängende Fassung zurück.

- Neue Kursarchiv-Anzeige (`arcHtml`, `arcLoad`) aus Version 95 übernehmen. Der Stand in `status.json` sollte auch dort `laeuft` = Startzeit und `fertig` = letztes Ende enthalten.
- Krypto holt die Dateiliste des Daten-Repos in `hyperliquid.yml` noch mit `ls-tree -r -l`. Auch dort das `-l` weglassen und die Größen mitzählen, sonst hängt der Lauf, sobald viele Dateien da sind.

## Speicherplatz
- Ab Version 95: US-Minutenkurse (`a1m`) und Minutenkurse aller Werte (`m1`) ziehen ins öffentliche Repo `Aktien-Kurse` (Secret `DATEN_KEY`). Im Zweig `kurse` bleiben die 5-Minuten-Fassung für den Chart, Tageskurse, Vorgeschichte und Sammlung.
- Nach dem Umzug: `Aktien-Kurse` etwa 765 MB, dazu rund 365 MB im Jahr. Darum bald auch `Aktien-Kurse-2027` anlegen: Die Minutenkurse 2027 gehen dann von selbst dorthin.
- `aktien-daten-JJJJ` aus Version 94 entfällt.
- GitHub gibt den alten Platz erst frei, wenn es selbst aufräumt. Die App zählt nur, was im aktuellen Stand liegt.

## Auswertung
- Paket 3 vom 28.12.2026 (Version 94) angesehen: 0 von 56 Strategien bestehen den Ehrlichkeits-Check, 15 knapp, 41 durchgefallen. Alle COT-Regeln durchgefallen. Gegenprobe „datasets“ in Ordnung.
- Ab Version 96 nutzt das Crash-Barometer das veröffentlichte Shiller-KGV aus „datasets“ statt der Schätzung ab 2023. Die Strategien rechnen unverändert mit ihrer eigenen Reihe.
- Ab Version 97: „Langer Vergleich mit dem All-World“ ab 1989 unter den Strategien und in Paket 3 (Weltindex MSCI ACWI, Dividenden geschätzt).
