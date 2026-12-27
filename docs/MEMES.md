# Memes

Memes teilt einen Link zum Originalbeitrag mit Reddit-Nutzernamen und unterdrückt die Discord-Vorschau. Bilder, Videos und Beitragstexte werden auf dem Server nicht erneut veröffentlicht. Expenses funktioniert unabhängig von Memes.

## Vor der Aktivierung

Für einen externen Discord-Bot verlangt Reddit eine **ausdrückliche Freigabe für diesen Anwendungsfall**. Beschreibe dabei auch die Ausgabe in Discord und die optionalen Tagesposts. Ein vorhandener API-Schlüssel allein belegt diese Freigabe nicht. Beachte die [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) und die [Hinweise zu Zugang, OAuth und Limits](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki). Lass Memes ohne Freigabe entladen.

Prüfe vor dem Betrieb die [Developer Terms](https://redditinc.com/policies/developer-terms) (§§ 5.2 und 7), die [Data API Terms](https://redditinc.com/policies/data-api-terms) (§§ 2–4) sowie die Auflagen der jeweiligen Rechteinhaber. Reddit-Beiträge und Marken sind von der MIT-Lizenz dieses Projekts ausgenommen. Veröffentliche vorab eine für deine Instanz passende Datenschutzerklärung mit Kontakt und Löschweg. Ergänze dazu die Angaben unten um die tatsächlichen Betreiber-, Hosting-, Protokoll- und Aufbewahrungsdaten.

## Einrichtung in Discord

Ersetze `[p]` durch dein Red-Präfix, zum Beispiel `!`. Auf Unraid installierst du die [Abhängigkeiten](../memes/info.json) einmalig mit `[p]pipinstall asyncpraw>=8,<9 python-dotenv>=1,<2`. Reds Downloader übernimmt das bei der Installation aus dem Repository.

1. Lade Memes mit `[p]load memes`. Nach einem Update genügt `[p]reload memes`.
2. Schicke dem Bot als **Bot-Owner** eine Direktnachricht mit **`[p]memeapi`**. Du siehst den Status und die Quelle des Zugangs. Gib Schlüssel ausschließlich ins Formular ein.
3. Wähle **Reddit einrichten**. Trage die Client-ID und das Client-Secret deiner Reddit-App sowie deinen Reddit-Namen ein. Sowohl `DeinName` als auch `u/DeinName` funktionieren. Memes erstellt den [User-Agent](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki) automatisch.
4. Teste in einem Serverkanal mit `[p]post memes`. Der Status „geladen“ bestätigt die lokale Einrichtung. Erst die Anfrage prüft, ob Reddit die Daten akzeptiert.

Zum Wechseln der Zugangsdaten öffnest du das Formular erneut. Red speichert die Werte botweit unter `reddit`. Alle Cogs, die diesen Dienst nutzen, teilen sich den Zugang. Memes übernimmt Änderungen ohne Neustart. Die Eingabefelder bleiben beim erneuten Öffnen leer.

## Weitere APIs

Wähle unter `[p]memeapi` den Button **Weitere API einrichten**. Er öffnet [Reds API-Formular](https://docs.discord.red/en/stable/cog_guides/core.html#set-api). Trage den Dienstnamen und die vom jeweiligen Cog verlangten Felder ein. Verwende pro Zeile einen Feldnamen und einen Wert, getrennt durch ein Leerzeichen. Der passende Cog übernimmt die Anbindung. Als Meme-Quelle unterstützt diese Version Reddit.

| Befehl für den Bot-Owner | Wirkung |
| --- | --- |
| `[p]set api` | Öffnet die allgemeine Einrichtung auch ohne geladenes Memes. |
| `[p]set api <dienst>` | Gibt den Dienstnamen vor. Ersetze `<dienst>` durch den Namen aus der Anleitung des Cogs. |
| `[p]set api list` | Zeigt die in Red gespeicherten Dienste und Feldnamen ohne Werte an. |
| `[p]set api remove reddit` | Löscht den gesamten Reddit-Zugang in Red für alle Cogs. Andere Dienste bleiben erhalten. |

Für `[p]set api reddit` heißen die Felder `client_id`, `client_secret` und `user_agent`. Das allgemeine Formular trennt Werte an Leerzeichen. Memes versteht dort die Kurzform `user_agent u/DeinName`. Nutze für einen vollständigen, auch für andere Cogs verwendbaren User-Agent bevorzugt **Reddit einrichten**.

## Alternative auf Unraid

Bei vorhandener Docker-Konfiguration musst du keine Werte erneut eingeben. Memes verwendet die erste eingerichtete Quelle in dieser Reihenfolge.

1. Reds gemeinsamer Dienst `reddit`.
2. Die Variablen mit dem Präfix `REDDIT_` im **Red-Container** oder in dessen privater `.env`.
3. Die bisherigen Namen `CLIENT_ID`, `CLIENT_SECRET` und `USER_AGENT` für bestehende Installationen.

```dotenv
REDDIT_CLIENT_ID=<OAuth-Client-ID>
REDDIT_CLIENT_SECRET=<OAuth-Client-Secret>
REDDIT_USER_AGENT="linux:<App-Kennung>:v1.0 (by /u/<Reddit-Name>)"
```

Ersetze die Platzhalter. Binde eine private `.env` bei Bedarf schreibgeschützt im Arbeitsverzeichnis des Bot-Prozesses ein. Halte sie außerhalb des Cog-Verzeichnisses, des Git-Checkouts und der Runner-Freigabe. Innerhalb derselben Namensgruppe haben Container-Variablen Vorrang vor den Werten in der Datei. Übernimm Container-Änderungen in Unraid. Änderungen an der Datei liest `[p]reload memes` ein.

Bei unvollständigen Angaben bleibt der Versand aus. `[p]memeapi` nennt die fehlenden Felder. Memes ergänzt sie nie aus einer anderen Namensgruppe. **Beim Entfernen des Dienstes aus Red kann ein vorhandener Docker-Zugang wieder aktiv werden.** Zum vollständigen Abschalten entferne auch alte Variablen und Dateieinträge oder entlade den Cog. Für einen einzelnen Server genügt `[p]memechannel off`, um die Tagesposts zu beenden.

Frühere Versionen gaben das Client-Secret auf der Konsole aus. Ersetze verwendete alte Zugangsdaten und überprüfe die Aufbewahrung alter Logs.

## Bedienung

Diese Befehle gelten auf Discord-Servern. Aktiviere für Textpräfixe wie `!` den Message Content Intent. Im Zielkanal braucht der Bot die Rechte zum Anzeigen und Schreiben. Zum Aufräumen braucht er zusätzlich Zugriff auf den Nachrichtenverlauf.

| Befehl | Wirkung | Standardberechtigung |
| --- | --- | --- |
| `[p]post memes` | Sendet einen zufälligen Link aus r/memes in den aktuellen Kanal. Andere öffentliche Subreddits können mit ihrem Namen ohne `r/` angegeben werden. | Kanalzugriff |
| `[p]memechannel #memes` | Aktiviert den täglichen Link aus r/memes für einen Textkanal dieses Servers. Erneutes Setzen ersetzt das Ziel. | Server verwalten |
| `[p]memechannel off` | Schaltet Tagesposts ab und entfernt die gespeicherte Zuordnung. | Server verwalten |
| `[p]memedelete` | Entfernt die heutigen, von dieser Cog-Version erzeugten Meme-Links des Bots im aktuellen Kanal. Andere Links und Nachrichten bleiben erhalten. | Nachrichten verwalten |

Die Automatik ist anfangs ausgeschaltet. Sie läuft um **21 Uhr nach Berliner Zeit**, auch nach der Zeitumstellung. Ein alter fest codierter Kanal wird nicht übernommen. Wenn Red zu diesem Zeitpunkt offline ist, entfällt der Beitrag. Der Tageswechsel für `[p]memedelete` richtet sich ebenfalls nach Berlin.

Der Cog prüft bis zu 50 aktuelle Beiträge aus der Rubrik „Hot“. Er berücksichtigt Bilder und Videos und überspringt als NSFW markierte Communitys und Posts, Spoiler, angeheftete oder als entfernt markierte Beiträge sowie fehlende Autorenangaben. Diese Kennzeichnungen garantieren keine inhaltliche Eignung. Begrenze die Befehlsrechte in Red passend zu deinem Server.

## Datenschutz und Löschung

- **API-Zugänge** werden bei Einrichtung über das Discord-Formular an den Bot übermittelt. Red speichert sie zentral, bei Reddit einschließlich des Namens im User-Agent. Installierte Cogs können gemeinsame API-Daten lesen. Schütze Reds Datenverzeichnis und Sicherungen. Entferne den Dienst bei Bedarf mit `[p]set api remove reddit` und widerrufe nicht mehr benötigte Schlüssel beim Anbieter.
- **Discord** verarbeitet die Befehlsnachricht und zeigt die Antwort im jeweiligen Kanal an. Der Bot prüft für `[p]memedelete` den heutigen Kanalverlauf. Er legt keine eigene Kopie des Verlaufs an. Die optionale Zuordnung von Server-ID und Kanal-ID bleibt in Red gespeichert, bis sie mit `[p]memechannel off` entfernt wird.
- **Reddit** erhält den angefragten Subreddit-Namen, die technischen Verbindungsdaten des Bots und die App-Authentifizierung. Der Cog sendet keine Discord-Nutzerkennungen an Reddit. Der Bot verarbeitet die Treffer vorübergehend im Arbeitsspeicher. Wer einen Link öffnet, verbindet sich direkt mit Reddit. Dazu gelten die [Datenschutzhinweise von Reddit](https://www.reddit.com/policies/privacy-policy).
- **Löschanfragen** richtest du mit dem Link zur Discord-Nachricht an die Servermoderation oder den Bot-Betreiber. Eigene Befehlsnachrichten kannst du in Discord selbst löschen. Eine Bot-Antwort enthält den Reddit-Nutzernamen und einen Link ohne Beitragstitel. Discord.py versucht, sie nach 24 Stunden zu löschen. Ein Neustart oder fehlende Rechte können das verhindern.
- **Betreiber** müssen verbliebene Nachrichten überprüfen und bei Löschungen auf Reddit, berechtigten Anfragen oder Einstellung des Betriebs die betreffenden Links und Namensangaben umgehend entfernen. Der Cog synchronisiert Löschungen auf Reddit nicht automatisch. Für einzelne oder ältere Beiträge nutze die Discord-Moderation.
