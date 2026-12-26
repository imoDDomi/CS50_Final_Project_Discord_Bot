# Datenverarbeitung und Löschung

Diese Übersicht beschreibt die beiden Cogs. Für eine konkrete Bot-Instanz
ergänzt der Betreiber vor der Freigabe seine Kontaktdaten, Hosting und
Protokollierung, Aufbewahrung, Empfänger und die jeweiligen Rechtsgrundlagen.
Veröffentliche die fertige Datenschutzerklärung im Developer Portal und
verlinke sie in der Bot-Hilfe. Beachte die [Plattformregeln](THIRD_PARTY_NOTICES.md).

## Expenses

- **Kanal und Zugriff.** Die Serververwaltung legt einen Textkanal fest. Nur
  dort können Mitglieder mit Zugriff auf den Nachrichtenverlauf eine Auswertung
  starten. Jedes Mitglied mit Sicht auf neue Nachrichten sieht das Ergebnis.
  Prüfe die Kanalrechte auch für neue Mitglieder und kündige den Zweck des
  Kanals vorab an. Verwende keine Zahlungsdaten, Belege oder Klarnamen als Spieltitel.
- **Verarbeitung.** Bei einer Anfrage liest Red den gewählten Zeitraum über
  die Discord-API. Die Auswertung nutzt Nachrichteninhalt, Zeitpunkt, Discord-ID
  und Anzeigenamen. Ausgewertet werden passende Zeilen. Der Cog sendet diese
  Daten an keinen externen Diagrammdienst. Berechnung, Rendering und
  Blättern erfolgen im Arbeitsspeicher der Bot-Instanz.
- **Speicherung.** Red Config speichert pro Server die Kanal-ID und
  eingegebene Spielaliase. Der Cog führt keine separate Datenbank über
  Personen oder Käufe. Die Originalnachrichten und die Bot-Ausgabe samt PNG
  liegen bei Discord. Der Bot versucht nach 120 Sekunden, die Auswertung zu
  löschen. Ein Neustart oder API-Fehler kann die Löschung verhindern.
- **Korrektur und Löschung.** Bearbeite oder lösche deine Einträge in Discord.
  Bereits erstellte Berichte ändern sich dadurch bis zum Ablauf nicht. Bitte
  die Moderation, verbliebene Nachrichten bei Bedarf zu entfernen.
  `[p]expensechannel off` löscht die Kanalbindung, `[p]gamealias Kürzel -`
  die jeweilige Regel. Entferne alle Regeln vor der Außerbetriebnahme.

## Memes

Red speichert pro Server die optionale Kanal-ID für den Tagespost.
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
