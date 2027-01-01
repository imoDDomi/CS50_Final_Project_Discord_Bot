# Spielausgaben, Filme und Memes für Red-DiscordBot

[![Tests und Deployment](https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/actions/workflows/deploy.yml/badge.svg?branch=main)](https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/actions/workflows/deploy.yml)
[![MIT](https://img.shields.io/badge/Lizenz-MIT-36b69a)](LICENSE.MD)

**Expenses** vergleicht Spielausgaben aus dem jeweils aufgerufenen Discord-Textkanal.
Ein Klick wechselt zwischen Übersicht, Spieltabelle und einzelnen Einträgen.
**Movies** meldet deutsche Digitalstarts und auf Wunsch auch Auslandsstarts mit deutscher Tonspur.
**Memes** verlinkt auf Wunsch öffentliche Reddit-Beiträge. Alle drei Cogs lassen
sich unabhängig voneinander laden.

[Unraid einrichten](docs/DEPLOYMENT.md) · [Auto-Reload](docs/AUTO_RELOAD.md) · [Movies](docs/MOVIES.md) · [Memes](docs/MEMES.md) · [Datenschutz](PRIVACY.md) · [Änderungen](CHANGELOG.md)

## Movies in Discord

`!movies` zeigt die heutigen Digitalstarts, `!movies week` die letzten sieben Tage.
Mit `!movies search Dune` findest du auch ältere Filme. Für Deutschland zeigt
der Bot die Anbieter nach Abo, kostenlosen und werbefinanzierten Angeboten,
Leihe und Kauf. Dazu kommen Poster, Genre, Laufzeit, FSK, IMDb und Trailer.

Mit **Movie of the Night** prüft Movies zusätzlich Österreich, die Schweiz,
die USA, Großbritannien, Kanada und Australien. Im Ausland zählt nur eine beim
jeweiligen Anbieter bestätigte deutsche Tonspur. Ein ausländisches Angebot
kann regional beschränkt sein.

Die Filme stehen untereinander in einer Nachricht. Lange Listen wechseln
automatisch in eine kompakte Ansicht. Für besonders viele Treffer kann der
Bot die vollständige `Filmliste.txt` im selben Post anhängen. Erlaube ihm
dafür **Dateien anhängen**.

Mit `!movies setchannel #bot` aktivierst du die Tagesliste. Der Bot prüft
**täglich um 15:00 Uhr Berliner Zeit** und sendet bei neuen Filmen eine
Nachricht. Ohne Treffer bleibt der Kanal ruhig. Mit `!movies preview` und dem
Recht **Server verwalten** kannst du die nächste Liste im aktuellen Kanal prüfen. Der
Termin und die bereits gemeldeten Filme bleiben unverändert.
[Einrichtung, Beispiel und Quellen](docs/MOVIES.md)

## Expenses in Discord

| `!compare 7d` | `!broke @Mira 7d` |
| --- | --- |
| ![Vergleich mit gestapelten Balken nach Person und Verlauf pro Tag](docs/images/compare.png) | ![Miras Spiele nach Betrag und zeitlicher Verlauf](docs/images/broke.png) |

Die Vorschauen verwenden [fiktive Beispieldaten](scripts/examples.py).
Jede Farbe steht innerhalb der Grafik für ein Spiel. Die Länge der Balken
zeigt den Gesamtbetrag, die farbigen Abschnitte zeigen die Anteile.

**Vor dem Einsatz mit echten Käufen** kläre mit Discord, ob die Verarbeitung
personenbezogener Ausgaben erlaubt ist. Die [Developer Policy, Punkte 15 und 16](https://support-dev.discord.com/hc/en-us/articles/8563934450327-Discord-Developer-Policy)
schränkt die Nutzung von Finanzinformationen ein und untersagt Profilbildung.
Verwende bis zur Klärung fiktive Werte. Lade keine Belege oder Zahlungsdaten hoch.
Prüfe auch die [Betreiberhinweise](THIRD_PARTY_NOTICES.md).

### Einträge schreiben

Schreibe pro Zeile einen positiven Eurobetrag und einen Spielnamen direkt in
den Ausgabenkanal. Ein Präfix ist für Einträge unnötig.

```text
10€ Fortnite
4,99 € Clash of Clans
2.50€ RocketLeague
```

Der Cog liest den Kanalverlauf erst bei einer Abfrage. Er überspringt Bots,
Webhooks und ungültige Zeilen. Beträge haben höchstens sieben Vorkommastellen
und zwei Nachkommastellen. Spiele dürfen bis zu 80 Zeichen lang sein.
Verwende keine Tausendertrennzeichen. Bearbeite oder lösche eine Originalnachricht,
um den nächsten Bericht zu korrigieren. Als Datum zählt der Zeitpunkt der Nachricht
in **Europe/Berlin**.

### Auswertungen aufrufen

`[p]` steht für das eingestellte Red-Präfix, zum Beispiel `!`.

| Befehl | Ergebnis |
| --- | --- |
| `[p]compare` | Alle Personen mit gültigen Einträgen im gesamten Kanalverlauf |
| `[p]compare 30` oder `[p]compare 30d` | Letzte 30 Kalendertage einschließlich heute |
| `[p]broke @Mira` | Alle Spiele einer Person, nach Betrag sortiert |
| `[p]broke @Mira 2026-03` | März 2026 für Mira |
| `[p]compare 2026` | Kalenderjahr 2026 bis höchstens heute |
| `[p]compare 2026-03-01..2026-03-15` | Eigener Zeitraum einschließlich beider Tage |

Beide Befehle akzeptieren dieselben Zeiträume. Ohne Angabe gilt `alltime`.
Dabei zeigt die Grafik die Spanne vom ersten bis zum letzten passenden Eintrag.
Schreibe bei vierstelligen Tageszahlen das `d` dazu. Bei langen Verläufen
kann der Abruf etwas dauern. Pro Kanal läuft nur eine Abfrage gleichzeitig.

Der Bericht bleibt **30 Minuten ab Versand** im Aufrufkanal. Alle mit Zugriff
auf den Nachrichtenverlauf können die Ansicht wechseln und blättern. Dabei
sehen alle dieselbe Seite. Klicks verlängern die Zeit nicht. Der Bot verwendet
die Daten vom Zeitpunkt der Abfrage und liest den Verlauf beim Blättern kein
zweites Mal.

<details>
<summary>Was zeigen die Buttons unter der Grafik?</summary>

- **Übersicht** zeigt sechs Personen bzw. Spiele pro Seite. Die Skala bleibt
  beim Blättern gleich. Die fünf umsatzstärksten Spiele haben eigene Farben.
  Weitere Spiele sind im Vergleich und Verlauf grau zusammengefasst.
- **Spiele** zeigt im Vergleich die genauen Beträge je Person und Spiel.
  Eine dunkle Zelle mit Strich bedeutet, dass es keinen Eintrag gab.
  Die untere Zeile summiert alle Spiele, auch die auf anderen Seiten.
- **Einträge** zeigt Datum, Spiel und Betrag, im Vergleich auch die Person.
  Die neuesten Nachrichten stehen oben. Anzeigenamen können gekürzt sein.
  Accounts mit identischen Namen werden anhand der Discord-ID getrennt.
- **◀ und ▶** wechseln die Seite. Bei schnellen Klicks kann der Bot
  Zwischenseiten beim Anzeigen überspringen.
- Im **Verlauf** steht unter jedem Balken der Beginn des jeweiligen
  Zeitabschnitts. Bei längeren Zeiträumen fasst der Cog sieben Tage oder
  mehrere Kalendermonate zusammen. Randabschnitte können kürzer ausfallen.

<img src="docs/images/games.png" width="510" alt="Spiele als Zeilen und Personen als Spalten mit den jeweiligen Eurobeträgen">

</details>

### Schreibweisen zusammenführen

`Clash of Clans`, `clashofclans` und `Clash-of-Clans` haben denselben
Suchschlüssel. Großschreibung, Leerzeichen, Akzente und Satzzeichen spielen
keine Rolle. Der Cog erkennt auch Buchstabendreher wie `Fortntie`.
Er nutzt eine kleine [Liste bekannter Namen](expenses/data.py) und die
Schreibweisen im gewählten Bericht. Ab fünf Zeichen berücksichtigt er einen
Tippfehler, ab zwölf bis zu zwei. Bei Gleichstand bleibt der Titel separat.
Unterschiedliche Ziffernfolgen bleiben bei der automatischen Zuordnung getrennt.

Die Erkennung kann sich bei anderen Zeiträumen oder Personen ändern.
Wer **Server verwalten** darf, kann Zuordnungen für den ganzen Server festlegen.
Das funktioniert auch für historische Einträge.

| Befehl | Wirkung |
| --- | --- |
| `[p]gamealias CoC Clash of Clans` | Legt ein Kürzel fest |
| `[p]gamealias "Rocket L" Rocket League` | Legt einen mehrteiligen Alias fest |
| `[p]gamealias Fortnit Fortnit` | Hält einen eigenständigen Titel von der Tippfehlerkorrektur ausgenommen |
| `[p]gamealias CoC -` | Entfernt die manuelle Regel |

## Einmalige Einrichtung

Für eine bestehende [Red-Instanz](https://docs.discord.red/en/stable/install_guides/index.html)
mit Python 3.11 und Red 3.5.20 oder neuer aus der 3.5-Reihe. Getestet mit Red 3.5.26.
Aktiviere für Expenses den **Message Content Intent** im Discord Developer Portal
und in Red. Erlaube im Ausgabenkanal **Kanal ansehen**, **Nachrichtenverlauf lesen**,
**Nachrichten senden** und **Dateien anhängen**. Gib nur dem vorgesehenen Personenkreis
Zugriff auf diesen Kanal.

### Unraid und GitHub Actions

1. Folge der [Anleitung für den Runner](docs/DEPLOYMENT.md). Das öffentliche
   Repository erfordert besondere Vorsicht. Beschränke den Runner auf vertrauenswürdige
   Workflows, bevor du den Appdata-Ordner einbindest. Ein Push auf `main`
   startet die Tests. Die Kopie nach `/red-cogs/live` setzt einen erfolgreichen
   Test und die Repository-Variable `UNRAID_DEPLOY_ENABLED=true` voraus.
2. **Umstieg von v0.2** – Entlade die alten Einzeldateien unter ihrem bisherigen
   Namen, zum Beispiel mit `[p]unload Expenses Memes`. Sichere sie außerhalb von
   Reds Suchpfaden. Die Nachrichten bleiben im Discord-Kanal. Ein Datenimport entfällt.
   Wenn Memes lief, **erneuere das Reddit-Secret**, da es in alten Logs stehen kann.
3. Installiere als Bot-Owner nach dem ersten Deployment die zusätzlichen Pakete
   über [Downloader](https://docs.discord.red/en/stable/cog_guides/downloader.html#pipinstall).
   RapidFuzz und tzdata gehören in der getesteten Version bereits zu Red.

```text
[p]load downloader
[p]pipinstall Pillow>=10.3,<14 matplotlib>=3.8,<4
[p]addpath /red-cogs/live
[p]load expenses
```

4. Starte die Auswertung direkt im gewünschten Server-Kanal (z. B. `[p]compare` oder `[p]broke @Mira`).

Die Auswertung liest und postet immer nur in dem Kanal, in dem der Befehl
aufgerufen wurde. Nach 30 Minuten versucht der Bot, die Nachricht zu löschen.
Ein Neustart oder Discord-Fehler kann die Löschung verhindern. Mit
**Nachrichten verwalten** entfernt er auch den erfolgreichen Befehlsaufruf.

Nach weiteren Deployments genügt **`[p]reload expenses`**. Für alle drei Cogs
lautet der Befehl `[p]reload expenses memes movies`. Optional übernimmt das ein
[lokales Unraid-Skript](docs/AUTO_RELOAD.md).

### Movies ergänzen

1. Lade `[p]load movies`. Für die getestete Red-Installation sind alle
   benötigten Python-Bibliotheken bereits vorhanden.
2. Sende als Bot-Owner `[p]set api tmdb` per Direktnachricht und trage im
   Formular `token DEIN_LESETOKEN` ein. Für IMDb-Bewertungen richte mit
   `[p]set api omdb` auch `api_key DEIN_SCHLÜSSEL` ein.
3. Optional für Auslandsstarts per DM `[p]set api movieofthenight` öffnen.
   Im Formular `api_key DEIN_SCHLÜSSEL` für den Direktzugang oder
   `rapidapi_key DEIN_SCHLÜSSEL` für RapidAPI eintragen.
4. Teste im Serverkanal mit `[p]movies test`. Automatische Beiträge sind
   standardmäßig aus. [Anleitung und Schlüssel anfordern](docs/MOVIES.md)

### Memes ergänzen

Kläre vorab die [Reddit-Freigabe](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy).
Für die erste Installation auf Unraid nutze `[p]pipinstall asyncpraw>=8,<9 python-dotenv>=1,<2`
und anschließend `[p]load memes`.

1. Schicke dem Bot als Bot-Owner eine Direktnachricht mit **`[p]memeapi`**.
2. Klicke **Reddit einrichten** und trage Client-ID, Client-Secret und Reddit-Namen
   ins Formular ein. Memes erstellt den User-Agent und übernimmt die Daten sofort.
3. Teste im Serverkanal mit `[p]post memes`. Tagesposts sind anfangs aus.

Über **Weitere API einrichten** speicherst du Zugänge für andere Cogs in Red.
Bestehende Docker-Zugänge bleiben verwendbar. Die [Memes-Anleitung](docs/MEMES.md)
erklärt die Reihenfolge und das Entfernen von Zugängen.

### Ohne eigenen Runner installieren

Reds Downloader kann die Cogs alternativ direkt aus GitHub beziehen. Verwende
für jeden Cog nur einen Installationsweg, damit Red die gewünschte Kopie lädt.

```text
[p]load downloader
[p]repo add spielbot https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot main
[p]cog install spielbot expenses
[p]load expenses
```

## Projekt

Dominik Polo · [Ursprüngliche CS50-Videodemo](https://youtu.be/JW6xTww-7J0) ·
[Entwickeln und testen](CONTRIBUTING.md) · [Sicherheit melden](SECURITY.md)

Für den eigenen Code gilt die [MIT-Lizenz](LICENSE.MD). Die Lizenzen der
Abhängigkeiten, Plattformregeln und Hinweise zur Weitergabe stehen in den
[Lizenzhinweisen](THIRD_PARTY_NOTICES.md).
