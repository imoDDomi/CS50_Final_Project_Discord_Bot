# Mitwirken

Nutze für Entwicklung und Tests eine eigene Python-3.11-Umgebung.
Die Tests arbeiten mit fiktiven Daten und temporären Verzeichnissen.
Sie benötigen weder Discord-Login noch Reddit-Zugang oder NAS.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

Unter Windows nutze `py -3.11 -m venv .venv` und in PowerShell
`.\.venv\Scripts\Activate.ps1`. Linux-spezifische Prüfungen der Dateisperre
und symbolischer Links laufen in der GitHub-CI auf Ubuntu.

## Änderungen prüfen

1. Ergänze für Verhaltensänderungen einen Test. Halte Kanalbindung,
   Nachrichtenrechte, Datenlöschung und Cent-Beträge nachvollziehbar.
2. Erzeuge geänderte Vorschaubilder mit `python -m scripts.examples`.
   Prüfe Namen, Beträge und Legende auch bei 350 Pixel Anzeigebreite.
   Verwende ausschließlich fiktive Daten.
3. Aktualisiere bei neuen Abhängigkeiten `requirements.txt`, die passende
   `info.json`, Einrichtung und [Lizenzhinweise](THIRD_PARTY_NOTICES.md).
   Halte die Datenschutzhinweise aktuell.
4. Prüfe Workflow-Änderungen zusätzlich mit [actionlint](https://github.com/rhysd/actionlint).
   Beide Workflows verwenden ausschließlich lokale Schritte. Die Tests laufen
   auf GitHubs Ubuntu-Runner mit dem vorinstallierten Python 3.11. Führe für
   Pull Requests die Tests vorab lokal aus.
   Das Deployment kopiert nur die Dateien aus der Liste in
   [scripts/deploy.py](scripts/deploy.py). Ergänze diese und die zugehörigen Tests,
   falls neue Paketdaten benötigt werden.
5. Beschreibe im Pull Request die Auswirkungen auf bestehende Installationen
   und die ausgeführten Tests. Prüfe den Diff auf Zugangsdaten.

Mit einem Beitrag stimmst du der Veröffentlichung deines eigenen Codes unter
der [MIT-Lizenz](LICENSE.MD) zu. Bei Sicherheitsproblemen gilt der
[vertrauliche Meldeweg](SECURITY.md).
