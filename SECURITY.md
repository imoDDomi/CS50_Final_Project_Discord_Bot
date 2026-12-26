# Sicherheit

## Problem vertraulich melden

Melde Schwachstellen im aktuellen `main` über **Security → Report a vulnerability**,
sofern die [private Meldung auf GitHub](https://github.com/imoDDomi/CS50_Final_Project_Discord_Bot/security/advisories/new)
aktiviert ist. Wenn die Funktion fehlt, bitte den Maintainer über ein Issue
ohne technische Details um einen vertraulichen Meldeweg. Schicke keine
Bot-Tokens, Konfigurationsdateien, Screenshots echter Ausgaben oder privaten
Nachrichten. Für Meldungen zum Betrieb einer bestimmten Instanz kontaktiere
direkt die jeweilige Serververwaltung.

Beschreibe privat die betroffene Version, Voraussetzungen, erwartetes und
beobachtetes Verhalten sowie Auswirkungen anhand fiktiver Testdaten.

## Hinweise zum Betrieb

- **Alte Memes-Versionen** gaben Reddit-Zugangsdaten beim Start aus.
  Ersetze das alte Client-Secret, falls die Version lief. Prüfe Zugriffe auf
  Logs und Sicherungen und entferne offengelegte Werte auch dort.
- Ein Runner mit Schreibzugriff auf Cogs kann beim nächsten Laden Code in Red
  ausführen. Beschränke ihn vor der Einrichtung auf vertrauenswürdige Workflows.
  Das [Deployment-Handbuch](docs/DEPLOYMENT.md) beschreibt die Grenzen bei
  öffentlichen Repositories und die Wiederherstellung.
- Verwende den [Auto-Reload](docs/AUTO_RELOAD.md) nur mit isoliertem lokalen RPC.
  Gib dem Runner keinen Zugriff auf Docker, den Token oder das übrige Appdata.
- Bei Verdacht auf Manipulation stoppe den Runner und den Reload, isoliere den
  betroffenen Bot und prüfe Git-Historie, Workflow-Läufe und installierte
  Pakete. Stelle einen geprüften Stand wieder her und wechsle möglicherweise
  betroffene Zugangsdaten. Prüfe Benachrichtigungspflichten nach den
  [Discord Developer Terms](https://support-dev.discord.com/hc/en-us/articles/8562894815383-Discord-Developer-Terms-of-Service).
