# Notizen – offene Punkte (Aktien-Dashboard)

Stand: 28.12.2026, Version 94

## Beim nächsten Update in Krypto und Finanzen
- Meldungs-Schalter `cot` in die gemeinsame Schalterliste (`NT`, Gruppe Aktien) genauso eintragen, Standard aus.
- Korrigierte Steuerdatei `kurse.yml` und die gleiche Konstante `KURSE_YML` übernehmen (Liste ohne Dateigrößen). Bis dahin dort nicht „Kursarchiv → Einrichten“ drücken, sonst kommt die alte, hängende Fassung zurück.

## Speicherplatz
- Zweig `kurse`: rund 940 MB, Richtwert 1.000 MB. Die 5-Minuten-Fassung (`a5m`) wächst noch um etwa 230 MB, die Minutenkurse um etwa 290 MB im Jahr.
- Vorbereitet: eigenes öffentliches Repo `aktien-daten-JJJJ` je Jahr, Vorlage `vorlagen/daten-repo-kurse.yml`. Tom legt nur das leere Repo an, kein Schlüssel nötig. Läuft es, sammelt der Zweig `kurse` hier die Minutenkurse dieses Jahres nicht mehr doppelt.

## Auswertung
- Paket 3 nach dem ersten Lauf von Version 94 ansehen (Ehrlichkeits-Check, COT, Gegenprobe „datasets“).
