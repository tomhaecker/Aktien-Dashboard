# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 02.01.2027, Version 107

## Version 107 – KI-Kandidaten und Roboter-Werte fest in der App
- ✅ Tom am 02.01.2027: „Ja, können wir alles mal mit aufnehmen.“ 28 Aktien und 1 ETF neu (`NEU107`): die 24 KI-Kandidaten, dazu UBTech, Harmonic Drive, Schaeffler, Hyundai und der KraneShares Humanoid (KBOT).
- Sie haben Kurs, Chart, Bewertung und KI-Noten, zählen aber in keiner Strategie, keinem Papierdepot und keinem Test mit (`NUR_ZEIGEN`). Grund: erst im Nachhinein ausgesucht, der Rückblick wäre geschönt. Vorher-Nachher-Lauf ohne Netz: alle Strategien gleich.
- KI-Check hat eine eigene Liste „Roboter“ (`KI_ROB`, `KI_ROBX`). Toms Gedanke: Roboter sind ein echtes Produkt mit echtem Umsatz.
- Neue Werte bekommen ihre Kennzahlen noch am selben Tag (`fund_holen`), vorher erst am nächsten.
- BNY Mellon heißt an der Börse jetzt BNY statt BK.
- Nicht aufgenommen: Unitree (Shanghai, für Tom wohl nicht handelbar). Breiter iShares Robotics (RBOT.L) war schon drin.

## Version 106 – KI-Check
- ✅ Toms Wunsch vom 01.01.2027: je Aktie und Aktien-ETF drei Noten (nutzt KI selbst, hängt am KI-Boom, Gefahr durch KI) mit Begründung, dazu 24 neue Kandidaten. Steht in der Übersicht, auf jeder Aktienseite und in Paket 3.
- Toms These: Firmen, die KI nutzen, könnten wichtiger sein als die KI-Firmen selbst, auch wenn diese abstürzen. Darum die eigene Liste „Nutzt KI, wenig Boom“.
- Noten sind eine Einschätzung (`KI_TXT`, `KI_NEU`, Stand `KI_STAND`), keine Messung, und zählen bei keinem Signal mit. Gemessen sind nur: Kosten-Hebel aus SEC-Zahlen (`ki_hebel`, alle 30 Tage), Umsatz, Kurs gegen die Branche, Bilanz.
- Alle drei Monate nach den Quartalszahlen neu durchgehen, wenn Tom Bescheid gibt. Vorher die alten Noten mit Datum als `KI_ALT` aufheben, sonst lässt sich nicht prüfen, ob sie stimmten. `kik` = Kurs seit `KI_STAND`.

## Version 105 – feste Mischungen und ehrlichere Einschätzung
- ✅ Neue Strategien `mixg` (80 % Welt, 15 % Gold, 5 % Bitcoin) und `mixh` (60 % Welt mit 2× Hebel, 40 % Gold), einmal im Jahr angeglichen. Bestehende Strategien unverändert.
- ✅ Ehrlichkeits-Check dafür (`fix_check`): vier Prüfungen. Ohne Kauf- und Verkaufssignal gibt es keinen Zufallsvergleich, darum höchstens „knapp“. Echte Dollar-Reihen ab 2002, nach Steuern: Welt 7,5 % im Jahr (Rückgang 58), mixg 10,4 (50) = knapp, mixh 10,4 (60) = durchgefallen. mixg ohne Bitcoin ab 2014: 8,3 gegen 8,4 bei der Welt, der Vorsprung kommt dort also nur vom Bitcoin.
- ✅ Einschätzung bei Einzelaktien: nur noch Trend und Qualität. „Stark“ = über der 200-Tage-Linie und Note ab 70, „Schwach“ = darunter und Note unter 35, sonst „Mittel“. Nicht mehr „Kaufen/Halten/Verkaufen“, denn sonst stünde bei rund 110 von 223 Aktien „Kaufen“. ETFs behalten die Trend-Regel. Die Hürden bleiben als Info.

## Misch-Depot-Test (Tom, 31.12.2026, nur Auswertung, nichts gebaut)
60 Mischungen und Regeln, Monatswerte in Euro, 10.000 € einmalig, einmal im Jahr zurück auf die Sollgewichte, nach 0,1 % Kosten und Steuer (ohne Vorabpauschale). Welt = MSCI World mit geschätzten Dividenden, ab 2008 ACWI. 2×-Fonds nachgebaut (gegen SSO und QLD geprüft). Rendite im Jahr | größter Rückgang:
- Ab 1974: Welt 9,2 | −56 · Welt 80 Gold 20: 9,1 | −44 · Welt 2×: 11,0 | −87 · 60 % Welt 2× + 40 % Gold: 10,8 | −57, in allen fünf Jahrzehnten vor der Welt, aber nur mit Gold über etwa 4 % im Jahr; Zufallsprobe mit Mehrfach-Strafe nicht bestanden (p = 0,58) · 2× nur im Trend, sonst Gold: 12,1 | −56
- Trendregeln sind wackelig: „2× im Trend, sonst Gold“ ab 2015 je nach Signal in Euro oder Dollar 8,0 oder 14,0 (Welt 10,2). Einen Monat später gehandelt schrumpft der Vorsprung ab 1974 auf gut 1 Punkt, Rückgang −82.
- Ab Juli 1997: Welt 6,9 | −56 · Small Value 20 %: 7,7 · Schwellenländer 20 %: 6,8 · Immobilien 20 %: 7,4 · Anleihen 40 %: 6,2 | −33 · Nasdaq 50 %: 9,9 | −70
- Ab November 2015: Welt 10,1 | −20 · 5 % Bitcoin: 16,8 | −21 · 80/15/5 Welt/Gold/Bitcoin: 17,2 | −18. Das meiste aus 2017; Start 2022: 9,1 gegen 9,8 bzw. 11,2.
- Keine Mischung besteht in allen Zeiträumen die Zufallsprobe mit Mehrfach-Strafe.
- ✅ Beide Vorschläge gebaut in Version 105 (Tom: „Mach einfach alles, was du für sinnvoll hältst.“)

## Version 104 – ehrlichere Aktienbewertung
- ✅ erledigt: „Kaufzone“ heißt „günstiger als sonst“, „Verkaufszone“ heißt „teurer als sonst“, mit Hinweis „kein Kaufsignal“ bzw. „kein Verkaufssignal“. Rechenregeln und Strategien unverändert (Strategie „value“ nur umbenannt).
- ✅ erledigt: Warnung „Umsatz schrumpft“ bei Aktien, die günstiger als sonst sind (Umsatz unter Vorjahr oder über 3 Jahre rückläufig): Liste, Aktienseite, Telegram, Paket 3.
- ✅ erledigt: Bilanzposten, die mehr als 400 Tage hinter dem neuesten Abschluss liegen, zählen nicht mehr. Bei der SEC wird weitergesucht, wenn ein Begriff nicht mehr benutzt wird. Cashflow, Investitionen, Umsatz und Gewinn stammen aus demselben Zeitraum. Dadurch ändern sich viele Noten etwas (AMZN etwa 93 → 78). COP, ABNB, COIN melden Investitionen unter keinem passenden Begriff, dort bleibt der freie Cashflow leer.
- ✅ erledigt (Aktien 105, Krypto 174, Finanzen 64): In den Einstellungen für Benachrichtigungen stand noch „Kaufzone“/„Verkaufszone“. Der Teil ist in allen drei Apps wortgleich, deshalb beim nächsten gemeinsamen Update in allen dreien ändern.
- ✅ erledigt in Version 105: Die Ampel der Einzelaktien (halten/kaufen/verkaufen) und die 3 Kauf-Hürden rechnen weiter mit günstig = gut, teuer = schlecht. Der Test spricht dagegen.

## Untersuchung zur Aktienbewertung (31.12.2026)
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
**Depot-Test (31.12.2026):** dieselben 1.435 Firmen, je Regel 80 Depots mit 20 Aktien (Zufallsauswahl unter den Treffern, versetzter Start), nach 0,1 % Kosten und Steuer, freies Geld im All-World. Vorsprung vor dem All-World in Punkten je Jahr: ganze Zeit ab 2012 | bis Mitte 2019 | seit Mitte 2019.
- irgendwelche Firmen: +0,4 | +2,9 | −0,2 · Qualität + Wachstum: +1,5 | +4,8 | −1,3
- dazu nahe am Hoch: +3,0 | +7,3 | −3,0 · statt dessen nach 5–12 % Rücksetzer: +1,9 | +5,1 | −3,1
- nahe am Hoch mit Stopp 15 / 20 / 30 %: −0,4 / +0,5 / +1,3, seit Mitte 2019 −6,3 / −4,6 / −4,5
- nahe am Hoch + starke Branche: +4,4 | +7,4 | −3,2 · + Quartalsgewinn über 15 % höher als im Vorjahr: +2,0 | +5,0 | −2,0 · mit beidem und stärker als der Markt: +2,9 | +5,1 | −3,5
- Nur ab 10 Mrd. Umsatz mit allen Filtern auch seit Mitte 2019 vorn (+1,9), aber meist nur drei Treffer gleichzeitig. Kein Beleg.
- Fazit: Der Vorsprung stammt aus den Jahren vor 2019, in denen auch die meisten Kurse verschwundener Firmen fehlen. Frühere Analystenschätzungen gibt es nicht kostenlos, nicht getestet.
- Verworfen: neue Kaufnote (Hauptnote): Qualität, Wachstum, Kursstärke (nah am Hoch); Warnung „günstig, aber schwach“; Zusatz, dass „teuer“ kein Verkaufssignal ist.
- Neue Strategie nach dieser Regel: nach dem Depot-Test nicht gebaut.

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
