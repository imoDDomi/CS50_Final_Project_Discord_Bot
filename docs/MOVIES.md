# Movies für Red-DiscordBot

Movies meldet **den ersten bei TMDB eingetragenen Digitalstart eines Films in
Deutschland**, sobald JustWatch über TMDB mindestens ein Angebot für Deutschland
liefert. Die Liste enthält alle gemeldeten Plattformen. Preise und Tonspuren
spielen keine Rolle.

## So sieht eine Filmkarte aus

> 🎬 **Neu digital · 31.12.2026**
>
> **Sternenwind (2026)**<br>
> ⭐ IMDb 7,5/10 · 2 Std. 08 Min. · FSK 12<br>
> Drama · Abenteuer<br>
> Digitalstart in Deutschland am 31.12.2026
>
> **Abo** Filmclub · Filmplus<br>
> **Kostenlos** Mediathek<br>
> **Leihe & Kauf** Filmshop
>
> ▶ Trailer DE · Angebote ansehen

Fiktives Beispiel. Im Bot sind Filmtitel, IMDb, Trailer und Angebotsübersicht
verlinkt, sofern vorhanden. Die Angebotsübersicht führt zur deutschen
Anbieterseite des Films bei TMDB. Dort findest du die weiterführenden Links.
Ein Anbieter mit identischen Leih- und Kaufmöglichkeiten erscheint einmal
unter **Leihe & Kauf**. Eigene Zusatzabos bleiben separat erkennbar.

## Einrichten

`[p]` steht für dein Red-Präfix, zum Beispiel `!`. Nutzt du den
[Unraid-Runner](DEPLOYMENT.md) bereits, bleibt der Suchpfad `/red-cogs/live`
unverändert. Auf der getesteten Red-Installation ist kein zusätzliches
`pipinstall` nötig.

1. Lade als Bot-Owner `[p]load movies`.
2. Fordere in den [TMDB-Kontoeinstellungen](https://www.themoviedb.org/settings/api)
   einen API-Zugang an. Sende **`[p]set api tmdb`** als Direktnachricht an Red.
   Klicke den Button von Red an. Trage erst im Formular `token DEIN_LESETOKEN`
   ein. Ersetze den Platzhalter durch den vollständigen **API Read Access Token**
   ohne `Bearer`. Alternativ akzeptiert Movies `api_key DEIN_API_KEY` für den
   kürzeren v3-Schlüssel. Wenn beide hinterlegt sind, hat `token` Vorrang.
3. Für IMDb-Bewertungen einen [OMDb-Schlüssel](https://www.omdbapi.com/apikey.aspx)
   anfordern und ggf. über die E-Mail aktivieren. Öffne per DM mit
   **`[p]set api omdb`** ein zweites Formular. Gib dort `api_key DEIN_SCHLÜSSEL`
   ein. Bei fehlendem Zugang, einem Fehler oder noch fehlender Bewertung
   steht auf der Karte „IMDb –“.
4. Erlaube dem Bot im Zielkanal **Kanal ansehen**, **Nachrichten senden** und
   **Links einbetten**. Teste im Server mit `[p]movies test` oder
   `[p]movies search Dune`. Der Bot übernimmt geänderte Schlüssel ab der
   nächsten Anfrage. Es ist kein Reload nötig.
5. Mit **`[p]movies setchannel #bot`** aktivierst du die tägliche Nachricht
   und startest sofort die erste Prüfung. Ersetze `#bot` durch deinen Kanal.

Trage Schlüssel nur in die [Formulare von Red](https://docs.discord.red/en/stable/cog_guides/core.html#set-api)
ein. Ein GitHub-Secret oder ein Zugang für den Runner ist dafür unnötig.

## Befehle

| Befehl | Wirkung |
| --- | --- |
| `[p]movies` | Heutige Digitalstarts mit Anbietern |
| `[p]movies week` | Letzte sieben Kalendertage einschließlich heute |
| `[p]movies search Dune` | Bis zu fünf passende Filme, auch ältere Titel und Filme ohne gemeldeten Anbieter |
| `[p]movies test` | Vorschau mit bis zu drei aktuellen Wochenstarts im Aufrufkanal |
| `[p]movies status` | Konfiguration und letzte automatische oder manuelle Prüfung seit dem Laden |
| `[p]movies credits` | Quellen und Lizenzhinweise |
| `[p]movies setchannel #bot` | Kanal einstellen und erste Prüfung starten |
| `[p]movies check` | Daten neu abrufen und die automatische Tagesliste im Zielkanal aktualisieren |
| `[p]movies setchannel off` | Automatik abschalten und die gespeicherten Serverdaten von Movies entfernen |

Für `setchannel` und `check` brauchst du **Server verwalten**. Manuelle
Ansichten erscheinen im Aufrufkanal. Nur die Automatik und `check`
aktualisieren die gemeinsame Nachricht im gewählten Zielkanal.

## Wann erscheint ein Film?

- Der Bot prüft nach dem Laden und anschließend stündlich, solange ein Kanal
  eingerichtet ist. Der Kalendertag richtet sich nach **Europe/Berlin**.
- Die erste Prüfung beginnt mit dem Einrichtungstag. Danach prüft der Bot
  zusätzlich bis zu sechs zurückliegende Tage. So kann er Titel nachtragen,
  deren Plattform erst später gemeldet wird. Auf der Karte bleibt der
  ursprüngliche Digitalstart sichtbar.
- Der erste Treffer erzeugt eine Nachricht. Weitere Titel und geänderte
  Plattformen ergänzt der Bot am selben Tag per Bearbeitung. Ein neuer Anbieter
  für einen bereits gemeldeten Film löst am Folgetag keine weitere Meldung aus.
  Ohne Treffer bleibt der Kanal ruhig.
- Pro Seite erscheinen bis zu drei Filmkarten. Personen mit Zugriff auf den
  Kanalverlauf blättern gemeinsam. Die Buttons manueller Listen laufen nach
  30 Minuten Inaktivität ab. Für aktuelle Daten erneut `[p]movies` oder
  `[p]movies week` verwenden.
- Hat die Moderation den Tagespost gelöscht, erstellt Movies am selben Tag
  keinen Ersatz. Ein Kanalwechsel oder eine Neueinrichtung nach `off` startet
  die Erfassung neu.

**Grenzen der Daten** ergeben sich aus dem [regionalen Digitaldatum bei TMDB](https://developer.themoviedb.org/docs/region-support)
und den [Angebotsdaten von JustWatch](https://developer.themoviedb.org/reference/movie-watch-providers).
Ein Kinostart, eine Blu-ray oder ein bloßer Katalogwechsel zählt nicht als
Digitalpremiere. Fehlende Einträge können eine Meldung verzögern oder verhindern.
Die Suche zeigt verfügbare Anbieter auch dann, wenn ein Digitaldatum fehlt.
Ein Angebot in Deutschland garantiert keine deutsche Tonspur.

## Quellen und Nutzung

<img src="https://www.themoviedb.org/assets/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg" width="100" alt="TMDB">

This product uses the TMDB API but is not endorsed or certified by TMDB.

[TMDB](https://www.themoviedb.org/) liefert Filmdaten und Poster. Bei den
[Trailerlinks](https://developer.themoviedb.org/reference/movie-videos) bevorzugt
der Bot deutsche YouTube-Trailer, danach englische. [JustWatch](https://www.justwatch.com/de)
liefert die Anbieter über TMDB. Die IMDb-Bewertung kommt von
[OMDb](https://www.omdbapi.com/) unter [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
Movies stellt den Dezimalpunkt als Komma dar.

Beachte die [Bedingungen für den Betrieb](../THIRD_PARTY_NOTICES.md#movies)
und die [Hinweise zur Datenverarbeitung und Löschung](../PRIVACY.md#movies).
