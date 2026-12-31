# Movies für Red-DiscordBot

Movies prüft **täglich um 15:00 Uhr Berliner Zeit** auf neue Digitalstarts in
Deutschland. Ein Film erscheint in der Liste, wenn TMDB einen deutschen
Digitalstart und JustWatch über TMDB mindestens ein Angebot für Deutschland
meldet. Die Liste enthält alle gemeldeten Plattformen. Preise und Tonspuren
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

## Alle Filme in einer Nachricht

Für den Tagespost, die Wochenliste, die Vorschau und die Suche genügt
Scrollen im Chat. Es gibt keine Blätterbuttons und keine ablaufende Ansicht.

- Solange die Liste in die [Nachrichtengrenzen von Discord](https://docs.discord.com/developers/resources/message#embed-object-embed-limits)
  passt, stehen bis zu zehn Filmkarten mit Postern untereinander.
- Bei mehr Filmen oder langen Anbieterlisten fasst Movies die Einträge
  platzsparend zusammen. Discord erlaubt für alle Karten eines Posts insgesamt
  6.000 Zeichen. Auch die Links zählen mit.
- Wird die Liste länger, zeigt der Bot eine kürzere Übersicht und hängt
  `Filmliste.txt` an dieselbe Nachricht. Darin stehen alle Filme mit den
  verfügbaren Details, Plattformen und Links. Wenn selbst die Titel allein
  zu lang sind, enthält der Post die vollständige Liste nur als Datei.

Fehlt **Dateien anhängen**, zeigt der Bot die Übersicht mit einem Hinweis
auf die fehlende Berechtigung. Passt auch keine Titelübersicht in die Nachricht,
meldet `[p]movies status` das Problem beim Tagespost. Die Filme bleiben
für die nächste Prüfung ungemeldet.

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
4. Erlaube dem Bot im Zielkanal **Kanal ansehen**, **Nachrichten senden**,
   **Links einbetten** und für lange Listen **Dateien anhängen**.
   Teste im Server mit `[p]movies test` oder
   `[p]movies search Dune`. Der Bot übernimmt geänderte Schlüssel ab der
   nächsten Anfrage. Es ist kein Reload nötig.
5. Mit **`[p]movies setchannel #bot`** aktivierst du die tägliche Nachricht.
   Ersetze `#bot` durch deinen Kanal. Die erste Prüfung startet beim nächsten
   Termin um 15:00 Uhr.

Trage Schlüssel nur in die [Formulare von Red](https://docs.discord.red/en/stable/cog_guides/core.html#set-api)
ein. Ein GitHub-Secret oder ein Zugang für den Runner ist dafür unnötig.

## Befehle

| Befehl | Wirkung |
| --- | --- |
| `[p]movies` | Heutige Digitalstarts mit Anbietern |
| `[p]movies week` | Letzte sieben Kalendertage einschließlich heute |
| `[p]movies search Dune` | Bis zu fünf passende Filme, auch ältere Titel und Filme ohne gemeldeten Anbieter |
| `[p]movies test` | Vorschau der vollständigen Wochenliste im Aufrufkanal |
| `[p]movies status` | Zielkanal, Zeitplan, API-Konfiguration und letzte Prüfung seit dem Laden |
| `[p]movies credits` | Quellen und Lizenzhinweise |
| `[p]movies setchannel #bot` | Kanal für den nächsten 15-Uhr-Termin einstellen |
| `[p]movies check` | Status anzeigen, ohne Filmabfrage oder Versand |
| `[p]movies setchannel off` | Automatik abschalten und die gespeicherten Serverdaten von Movies entfernen |

Für `setchannel` und `check` brauchst du **Server verwalten**. Manuelle
Ansichten wie `[p]movies week` und `[p]movies test` können jederzeit Daten
abrufen. Sie erscheinen im Aufrufkanal und lassen den Tagespost unverändert.

## Wann erscheint ein Film?

- Der Zeitplan richtet sich nach **Europe/Berlin**. Auch bei Sommer- und
  Winterzeit bleibt der Termin bei 15:00 Uhr. Ist der Bot zu diesem Zeitpunkt
  offline oder schlägt der Abruf fehl, wartet er bis zum nächsten Termin.
  Ein Neustart oder Reload löst keine zusätzliche Prüfung aus.
- Der Bot prüft den aktuellen Tag und bis zu sechs Vortage, frühestens ab dem
  Einrichtungstag. So kann er am Folgetag auch Filme erfassen, die erst nach
  15:00 Uhr gelistet wurden. Die Karte zeigt das ursprüngliche Digitaldatum.
- Bei Treffern sendet der Bot eine gemeinsame Nachricht. Der Inhalt bleibt
  auf dem Stand dieser Prüfung. Ein weiterer Anbieter für einen bereits
  gemeldeten Film löst keine neue Meldung aus. Ohne Treffer bleibt der Kanal ruhig.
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
