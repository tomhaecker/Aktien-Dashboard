# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 30.12.2026, Version 103

## Sammelliste für Version 104 – bessere Aktienbewertung (Tom, 31.12.2026, noch keine Baufreigabe)
Toms These: sehr gute Qualitätsaktien kaufen, wenn sie günstig sind, und lange halten. Nachgerechnet mit 90 US-Aktien der heutigen Liste, 2010–2026, alle drei Monate, nur damals veröffentlichte Zahlen, mit Dividenden, vor Steuern. Ergebnis nach 3 Jahren (in Klammern alle Aktien der Liste an denselben Tagen):
- Qualität + günstig nach eigener KGV-Historie: 67 % (75 %). Schrumpft das Geschäft dabei: 41 % (73 %), schlecht in beiden Zeithälften.
- Qualität + Wachstum (Umsatz über 3 % im Jahr): 90 % (71 %).
- Qualität + Wachstum + mindestens 25 % unter dem Jahreshoch: 164 % (86 %), 71 % der Fälle besser als der All-World. Nur 30 Firmen, der Vorsprung kommt fast nur aus der zweiten Hälfte und von wenigen großen Gewinnern.
- Grenzen: nur heutige Firmen (geschönt), Zeiträume überlappen sich, viele Varianten probiert.
**Gegenprobe mit viel mehr Firmen (31.12.2026, Toms Frage): Der Rückschlag vom Hoch hält nicht.** 1.435 US-Firmen mit Kursen (Umsatz ab 1 Mrd. Dollar, ohne Banken und Immobilien, Bilanzen über die SEC-Schnittstelle „frames“), 2011–2026. Ergebnis nach 3 Jahren (in Klammern alle Firmen an denselben Tagen), dazu wie oft besser als der All-World:
- Qualität + günstig nach eigener Historie: 43 % (55 %), 42 % der Fälle.
- Qualität + Wachstum + 25 % unter dem Hoch: 57 % (65 %), 41 % der Fälle. Die +164 % oben waren Auswahl heutiger Gewinner.
- Qualität + Wachstum + Kurs höchstens 5 % unter dem Hoch: 49 % (41 %), 59 % der Fälle, im Minus 20 % statt 29 %. In beiden Zeithälften und auch bei Firmen ab 10 Mrd. Umsatz (64 % der Fälle).
- Qualität + teuer nach eigener Historie: 47 % (41 %), 59 % der Fälle.
- Grenzen: Bei 31 % der Fälle fehlt der Kurs (Firmen, die es nicht mehr gibt), 2011–2014 fast die Hälfte. KGV-Historie nur genähert (Kurs ÷ Gewinn ohne Aktienzahl), Wochenkurse, vor Steuern und Kosten, viele Varianten probiert.
- 💡 Neue Kaufnote (Hauptnote): Qualität, Wachstum, Kursstärke (nah am Hoch); Warnung „günstig, aber schwach“; Zusatz, dass „teuer“ kein Verkaufssignal ist.
- 💡 Neue Strategie daneben nach dieser Regel, mit Ehrlichkeits-Check nach Kosten und Steuer.
- 🐞 Datenfehler: veraltete Investitionen bei 16 Aktien (z. B. NVDA von 2012, AMZN) verfälschen den freien Cashflow; Bruttomarge kleiner als operative Marge bei 7 Aktien (AMZN, NFLX, ORCL, BA, CAT, RTX, DE); Schuldenquote TMUS 4,8 % unglaubwürdig. 47 von 223 Aktien haben eine Note ab 90, sie trennt kaum.

## Version 103 – geschätzter Einstandspreis der Aktionäre
- ✅ erledigt: Lila Linie im Kurs-Chart jeder Aktie (Ersatz für den Realized Price), dazu 30 % darunter. Täglicher Umschlag (Handelsmenge ÷ Aktienzahl) zieht den Durchschnitt zum Tageskurs; gezählt wird ein Drittel (Annahme). Aktienzahl aus den Bilanzen, höchstens alle 30 Tage neu (`data/aktienzahl.json`), rückwirkend immer die heutige Zahl.
- ETFs und Werte ohne passende Aktienzahl (BRK-B, AIR.DE, RHHVF, TM) bekommen eine grobe Linie nur aus dem Kurs (je Tag 0,36/252 Richtung Tageskurs; bei Aktien im Mittel 8 % neben der genaueren Linie). Nur Anzeige, die Strategie nutzt sie nicht.
- Ein- und ausschalten im Menü „Ansicht“, auch bei kurzen Kerzen. Das Menü endet jetzt immer über der Menüleiste.
- ✅ erledigt: neue Strategie `einst` (Tranchen unter der Linie, bei −15 % und −30 %, höchstens 10 Aktien, Rest All-World). Nachgerechnet ab 2010 nach Steuern: 15,1 % im Jahr, Rückgang 46 %. All-World 9,6 %, dieselben Aktien einfach halten 17,6 %. Ehrlichkeits-Check: durchgefallen (Messlatte sind dieselben Aktien).
- Dieselbe Tranchen-Regel bei 21 Coins geprüft (nur Auswertung, vor Steuern): bei 11 besser, bei 10 schlechter als Halten, im Mittel −5 % im Jahr gegen +14,5 %. Kleinere Coins lagen oft jahrelang unter der Linie. Darum nicht in Krypto eingebaut.

## Version 102 – Kurs-Korrekturen
- ✅ behoben: Yahoo mischt bei drei deutschen ETFs Dollar- und Eurokurse (`SXRV.DE` und `SXR8.DE` bis 31.10.2010, `DBXJ.DE` in fünf Abschnitten). Wird beim Laden umgerechnet (`kurs_korr`).
- ✅ behoben: falsche Einzeltage bei Wechselkursen (z. B. EUR/USD Oktober und Dezember 2008) und Novo Nordisk, zwei nicht verrechnete Splits der Deutschen Börse, Abspaltung Amrize bei Holcim (Juni 2025).
- Dadurch ändern sich Ergebnisse der Rangliste in Euro, die Regeln selbst sind unverändert. Nachgerechnet, aus 10.000 € ab 2010: Nasdaq 100 halten 160.000 € statt 123.000 €, S&P 500 halten 89.000 € statt 67.000 €, Zwei Stufen 54.000 € statt 58.000 €, S&P 2× 74.000 € statt 95.000 €. Der Ehrlichkeits-Check rechnet mit den Indizes und war nicht betroffen.
- Offen gelassen, weil die Ursache nicht belegt ist: `FRE.DE` am 11.06.2001 (−48 %). Liegt vor dem Zeitraum der Rangliste.

## Version 101
- ✅ erledigt: Zwei neue Strategien über zehn Sparten (Welt, Nasdaq 100, Schwellenländer, Immobilien, US-Staatsanleihen, Gold, Silber, Rohstoffe, Bitcoin, Ether): `mixa` = jede Sparte nur im Aufwärtstrend, `mixb` = nur die drei stärksten. Mit eigener Rechnung im Ehrlichkeits-Check (alle fünf Prüfungen, ab 2002) und Live-Mitschrift.
- Ergebnis zum Start: Beide fallen durch. Der kleinere Rückgang ist deutlich (25 bzw. 33 % statt 59 % beim All-World), der Vorsprung bei der Rendite ist nicht vom Zufall zu unterscheiden. Alle Sparten einfach halten (Krypto je 5 %, einmal im Jahr angeglichen) brachte 11,1 % im Jahr bei 41 % Rückgang, mehr als beide Regeln.
- Einzelaktien sind bewusst nicht dabei (heutige Großkonzerne würden den Rückblick schönen). Neun US-Branchen im Vorversuch: ohne Krypto schlechter.
- Fehlt eine der fünf zusätzlich geladenen Kursreihen, setzen beide Regeln in diesem Lauf aus; die Mitschrift holt die Tage im nächsten Lauf nach.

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
