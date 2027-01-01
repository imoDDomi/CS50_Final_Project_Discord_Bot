# Lizenzen und Plattformregeln

## Code weitergeben

Die eigenen Cogs **Expenses**, **Memes** und **Movies** stehen unter der [MIT-Lizenz](LICENSE.MD)
(Copyright © 2024 Dominik Polo). Lege den vollständigen Lizenztext mit
Urheberrechtshinweis auch dann bei, wenn du nur einen Cog oder wesentliche
Teile davon weitergibst.
Jedes Cog-Verzeichnis enthält dafür eine eigene Kopie der Lizenz.

Die Cogs verwenden eine separat installierte Red-Instanz. Dieses Repository
enthält weder Red noch Kopien der unten genannten Bibliotheken oder Schriftdateien.
Für die PNGs rendert Expenses die Schrift als Bildpunkte.

Wer ein Docker-Image oder ein anderes Paket mit Red weitergibt, muss auch die
[GPLv3 von Red](https://github.com/Cog-Creators/Red-DiscordBot/blob/V3/develop/LICENSE)
beachten. Prüfe für das konkrete Paket insbesondere die Abschnitte 4 bis 6.
Erhalte die Lizenz- und Urheberrechtshinweise, kennzeichne Änderungen an Red
und stelle bei Weitergabe von Objektcode den zugehörigen Quellcode auf einem
der dort vorgesehenen Wege bereit. Bilden Red und Erweiterungen ein gemeinsames
Werk im Sinne der GPL, gilt sie für das Gesamtwerk. Der Betrieb auf dem eigenen
NAS ohne Weitergabe von Kopien löst diese Veröffentlichungspflichten nicht aus.

## Separat installierte Komponenten

Die Tabelle erfasst die für die Cogs relevanten Laufzeitkomponenten.
Bei einer Weitergabe von Abhängigkeiten gelten die Lizenztexte der tatsächlich
ausgelieferten Versionen, einschließlich mitgelieferter Unterkomponenten.
Prüfe auch deren `LICENSE`- und `NOTICE`-Dateien im jeweiligen Paket.

| Komponente | Verwendung | Lizenz und Originalhinweise |
| --- | --- | --- |
| Red-DiscordBot | Laden der Cogs, Befehle und Konfiguration | [GNU GPLv3 und Zusatzhinweise](https://github.com/Cog-Creators/Red-DiscordBot/blob/V3/develop/LICENSE) |
| discord.py | Discord-Anbindung über Red | [MIT](https://github.com/Rapptz/discord.py/blob/master/LICENSE) |
| aiohttp | HTTP-Kommunikation | [Apache-2.0](https://raw.githubusercontent.com/aio-libs/aiohttp/master/LICENSE.txt) |
| tzdata | Zeitzonen für `zoneinfo`, falls Systemdaten fehlen | [Apache-2.0](https://github.com/python/tzdata/blob/master/LICENSE) |
| RapidFuzz | Vergleich von Spielnamen | [MIT](https://raw.githubusercontent.com/rapidfuzz/RapidFuzz/main/LICENSE) |
| Pillow | Zeichnen und Speichern der Diagramme | [MIT-CMU](https://pillow.readthedocs.io/en/stable/about.html#license) |
| Matplotlib | Liefert Schriftdateien für Expenses | [Matplotlib-Lizenz](https://matplotlib.org/stable/project/license.html) |
| DejaVu Sans | Beschriftung der Diagramme | [Bitstream Vera und Arev, DejaVu-Änderungen gemeinfrei](https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/mpl-data/fonts/ttf/LICENSE_DEJAVU) |
| Async PRAW und Async PRAW Core | Zugriff auf die Reddit Data API | BSD-2-Clause für [Async PRAW](https://github.com/praw-dev/asyncpraw/blob/main/LICENSE.txt) und [Async PRAW Core](https://raw.githubusercontent.com/praw-dev/asyncprawcore/main/LICENSE.txt) |
| python-dotenv | Konfiguration von Memes | [BSD-3-Clause](https://github.com/theskumar/python-dotenv/blob/main/LICENSE) |

Die Workflow-Tests lesen YAML-Dateien mit dem separat installierten
[PyYAML (MIT)](https://github.com/yaml/pyyaml/blob/6.0.3/LICENSE).

## Bot betreiben

Die Softwarelizenz erteilt keine Rechte an fremden Beiträgen, Bildern,
Marken oder personenbezogenen Daten. Die folgenden Punkte betreffen den
Betreiber der konkreten Bot-Instanz.

### Discord

- Veröffentliche eine aktuelle Datenschutzerklärung, verlinke sie im Developer
  Portal und mache sie über den Bot erreichbar. Erläutere Datenarten, Zweck,
  Empfänger und Löschung. Biete einen Kontakt für Meldungen, Korrekturen und
  Löschanfragen an. Schütze gespeicherte API-Daten durch Zugriffsbeschränkung
  und Verschlüsselung. Siehe [Discord Developer Terms, insbesondere Abschnitte 4 und 5](https://support-dev.discord.com/hc/en-us/articles/8562894815383-Discord-Developer-Terms-of-Service).
- **Expenses** verarbeitet im vorgesehenen Kanal Beträge zusammen mit
  Discord-Namen und IDs. Die [Discord Developer Policy, Punkte 15 und 16](https://support-dev.discord.com/hc/en-us/articles/8563934450327-Discord-Developer-Policy)
  untersagt Profilbildung und schränkt die Verarbeitung von Finanzinformationen
  stark ein. Ob die personenbezogene Auswertung echter Spielekäufe zulässig
  ist, lässt sich daraus nicht sicher ableiten. Kläre diesen Einsatz vorab mit
  [Discord](https://support-dev.discord.com/hc/en-us/requests/new).
  Nutze bis dahin fiktive Testdaten. Ein privater Kanal und die Zustimmung der
  Mitglieder ersetzen keine erforderliche Freigabe. Sammle keine Zahlungsdaten
  oder Belege.

### Movies

- Für den privaten, nichtkommerziellen Einsatz die [TMDB-Bedingungen zur
  Quellenangabe](https://developer.themoviedb.org/docs/faq) beachten. Movies
  verlinkt auf TMDB, verweist auf die Poster beim Bilddienst von TMDB und
  nennt die Quellen im Bot unter `[p]movies credits`. Erhalte diese Hinweise
  und die [Quellen in der Anleitung](docs/MOVIES.md#quellen-und-nutzung).
- Die deutsche Plattformliste stammt von **JustWatch** über [TMDB Watch Providers](https://developer.themoviedb.org/reference/movie-watch-providers).
  Die geforderte Nennung von JustWatch steht in der Filmliste und im optionalen Textanhang.
- Auslandsangebote und Tonspuren stammen optional von der
  [Streaming Availability API von Movie of the Night](https://www.movieofthenight.com/about/api).
  Prüfe die Bedingungen und das Kontingent deines
  [Direktzugangs oder RapidAPI-Abos](https://docs.movieofthenight.com/guide/authentication).
  Movies nennt die Quelle im Bot und im Textanhang.
- IMDb-Bewertungen stammen aus der [OMDb API](https://www.omdbapi.com/).
  OMDb nennt [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
  und beschränkt die Nutzung in seinen [Bedingungen](https://www.omdbapi.com/legal.htm).
  Der Bot zeigt die Bewertung mit deutschem Dezimalkomma. Prüfe vor einem
  öffentlichen oder kommerziellen Einsatz die Freigabe für deinen Bot.
- Filmplakate, Logos, Filmdaten und verlinkte YouTube-Trailer sind von der
  MIT-Lizenz des Quellcodes ausgenommen. Das Repository enthält keine dieser
  Mediendateien.

### Reddit

Aktiviere **Memes** erst, wenn Reddit den konkreten externen API-Einsatz
ausdrücklich genehmigt hat. Das gilt auch für das automatische Teilen von
Links. Beachte den freigegebenen Umfang, die Abruflimits und die Vorgaben
für die Kennzeichnung der App. Für kommerzielle Nutzung ist eine gesonderte
Vereinbarung erforderlich. Siehe [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy)
und [Data API Terms, Abschnitte 2 bis 4](https://redditinc.com/policies/data-api-terms).

Memes verlinkt auf den Originalbeitrag und lädt keine Mediendateien zu
Discord hoch. Bei der Anzeige von Nutzerinhalten verlangt Reddit den
Originalverweis, den Nutzernamen und eine klare Quellenangabe. Beschreibe
die Verarbeitung in deiner Datenschutzerklärung. Entferne nach Löschung
eines Beitrags oder Kontos die betroffenen Daten aus deinen eigenen
Beständen und prüfe dabei auch Bot-Nachrichten in Discord. Siehe
[Reddit Developer Terms, Abschnitte 5.2 und 7](https://redditinc.com/policies/developer-terms)
und [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki).
