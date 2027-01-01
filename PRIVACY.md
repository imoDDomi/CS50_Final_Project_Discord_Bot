# Datenverarbeitung und Löschung

Diese Übersicht beschreibt die drei Cogs. Für eine konkrete Bot-Instanz
ergänzt der Betreiber vor der Freigabe seine Kontaktdaten, Hosting und
Protokollierung, Aufbewahrung, Empfänger und die jeweiligen Rechtsgrundlagen.
Veröffentliche die fertige Datenschutzerklärung im Developer Portal und
verlinke sie in der Bot-Hilfe. Beachte die [Plattformregeln](THIRD_PARTY_NOTICES.md).

## Expenses

- **Kanal und Zugriff.** Auswertungen laufen immer im jeweils aufgerufenen
  Server-Kanal, sofern das Mitglied Zugriff auf den Nachrichtenverlauf hat.
  Jedes Mitglied mit Sicht auf neue Nachrichten sieht die aktuelle Seite.
  Zum Blättern prüft der Bot bei jedem Klick den Zugriff auf Kanal und Verlauf.
  Ein Seitenwechsel gilt für alle im Kanal.
  Prüfe die Kanalrechte auch für neue Mitglieder und kündige den Zweck des
  Kanals vorab an. Verwende keine Zahlungsdaten, Belege oder Klarnamen als Spieltitel.
- **Verarbeitung.** Bei einer Anfrage liest Red den gewählten Zeitraum über
  die Discord-API. Die Auswertung nutzt Nachrichteninhalt, Zeitpunkt, Discord-ID
  und Anzeigenamen. Ausgewertet werden passende Zeilen. Der Cog sendet diese
  Daten an keinen externen Diagrammdienst. Berechnung, Rendering und
  Blättern erfolgen im Arbeitsspeicher der Bot-Instanz. Dort hält der Cog
  die Auswertung und bis zu sechs gerenderte Seiten mit Alternativtext pro
  Bericht vor. Nach 30 Minuten ab Versand endet die Bedienung und der Cog
  gibt den Zwischenspeicher frei. Klicks verlängern diese Frist nicht.
- **Speicherung.** Red Config speichert pro Server nur eingegebene Spielaliase.
  Der Cog führt keine separate Datenbank über Personen oder Käufe. Die
  Originalnachrichten und die Bot-Ausgabe samt PNG liegen bei Discord. Der Bot
  versucht nach 30 Minuten, die Auswertung zu löschen. Ein Neustart oder
  API-Fehler kann die Löschung verhindern.
- **Korrektur und Löschung.** Bearbeite oder lösche deine Einträge in Discord.
  Bereits erstellte Berichte ändern sich dadurch bis zum Ablauf nicht. Bitte
  die Moderation, verbliebene Nachrichten bei Bedarf zu entfernen.
  `[p]gamealias Kürzel -` entfernt die jeweilige Regel. Entferne alle Regeln
  vor der Außerbetriebnahme.

## Movies

Red speichert pro Server den Zielkanal, den Beginn der Erfassung, die
Nachrichten-ID des letzten Tagesposts sowie die Prüftage mit den jeweils
gemeldeten Film-IDs. Bei jeder Prüfung begrenzt Movies diese Historie auf
sieben Kalendertage. Auch ein Prüftag ohne Treffer verhindert einen zweiten Lauf.
`[p]movies setchannel off` entfernt diese Serverdaten. Befehle, Filmlisten,
Poster-Vorschauen und optionale Textanhänge liegen bei Discord. Die Moderation
kann sie dort löschen.

Die Titelsuche übermittelt den eingegebenen Suchtext an TMDB. Verwende nur
Filmtitel. Für die IMDb-Bewertung erhält OMDb die IMDb-Film-ID. Bei aktivierter
Auslandsprüfung erhält Movie of the Night die TMDB-Film-ID, je nach Zugang
direkt oder über RapidAPI. Das gilt auch für Treffer der Titelsuche. Die Anfragen
enthalten keine Discord-Namen, Kanal- oder Benutzer-IDs. Movies führt keinen
Suchverlauf. Der Bot hält Filmlisten für wiederholte Abrufe im Arbeitsspeicher
und erstellt Textanhänge dort direkt für den Versand. Bewertungen verwendet er
bis zu 24 Stunden erneut. Bestätigte Auslandstonspuren bleiben bis zu
24 Stunden im Arbeitsspeicher. Bei Digitalstarts ohne gelisteten Anbieter
und ohne bestätigte deutsche Auslandstonspur merkt sich Movies botweit nur
die Film-ID und eine Ablaufzeit von 36 Stunden. Beim nächsten Listenabruf
entfernt der Cog abgelaufene Einträge. Titelsuchen erzeugen keine solchen
dauerhaften Einträge.

Red verwaltet die API-Schlüssel botweit. Andere installierte Cogs können sie
lesen. Mit `[p]set api remove tmdb`, `[p]set api remove omdb` oder
`[p]set api remove movieofthenight` kann der
Bot-Owner den jeweiligen Dienst für alle Cogs entfernen. Der nächste Abruf
verwendet die aktuelle Konfiguration. Weitere Hinweise in der
[Movies-Anleitung](docs/MOVIES.md).

## Memes

Red speichert pro Server die optionale Kanal-ID für den Tagespost.
Bei Einrichtung über Discord speichert Red die API-Zugänge botweit.
Der Reddit-User-Agent enthält den Reddit-Namen des Betreibers.
Installierte Cogs können die gemeinsamen Zugangsdaten lesen. Der Bot-Owner
kann den Dienst mit `[p]set api remove reddit` entfernen. Separat im Container
oder in einer Datei hinterlegte Daten bleiben dabei erhalten.
Der Bot übermittelt an Reddit den angefragten Subreddit-Namen und technische
Anfragedaten. Im Discord-Kanal erscheint ein Link mit Reddit-Nutzernamen.
Der Bot versucht nach 24 Stunden, die Antwort zu löschen. Details und
manuelle Löschung stehen in der [Memes-Anleitung](docs/MEMES.md#datenschutz-und-löschung).

## Auskunft und Kontakt

Wende dich bei Fragen, Verstößen oder Löschanfragen privat an die Moderation
deines Servers oder den Betreiber der jeweiligen Bot-Instanz. Teile dort
bei Bedarf einen Nachrichtenlink mit. Poste keine personenbezogenen Daten
in öffentlichen GitHub-Issues. Mit `[p]mydata 3rdparty` zeigt Red die
Datenschutzhinweise geladener Drittanbieter-Cogs. Reds eigene Speicherung ist
[getrennt dokumentiert](https://docs.discord.red/en/stable/red_core_data_statement.html).
Die Datenlöschung in Red entfernt keine Originalnachrichten aus Discord und
keine Kopien, die Dritte angelegt haben.
