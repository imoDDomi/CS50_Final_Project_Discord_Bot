# Mitwirken

Nutze für Entwicklung und Tests eine eigene Python-3.11-Umgebung.
Die Tests arbeiten mit fiktiven Daten und temporären Verzeichnissen.
Sie benötigen weder Discord-Login noch API-Schlüssel oder NAS. Für Movies
simuliert ein lokaler Testserver TMDB und OMDb mit fiktiven Filmdaten.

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

## Weitere Dienste für Memes

Nutze pro Dienst einen eigenen Namen in [Reds API-Verwaltung](https://docs.discord.red/en/stable/cog_guides/core.html#set-api).
Das Formular **Weitere API einrichten** ist bereits dafür verfügbar. Für einen
Dienst namens `example` mit einem Feld `api_key` genügt zum Lesen im Cog
der Helfer aus [memes/api.py](memes/api.py).

```python
from .api import ApiService

EXAMPLE = ApiService("example", ("api_key",))


async def load_example(bot):
    tokens = await bot.get_shared_api_tokens(EXAMPLE.name)
    _, values = await EXAMPLE.resolve(tokens)
    return values.get("api_key") or None
```

Ohne Red-Eintrag greift hier `EXAMPLE_API_KEY` im Container oder in der
privaten `.env`. Halte die unpräfixierten Variablen der Altinstallation
Reddit vorbehalten. Prüfe beim Ereignis `on_red_api_tokens_update` den
Dienstnamen, bevor du den zugehörigen Client erneuerst. Ergänze für neue
Meme-Quellen den eigentlichen Abruf, Inhaltsfilter, Herkunftsangaben sowie
Tests und Hinweise zu Nutzungsbedingungen und Datenschutz.

Mit einem Beitrag stimmst du der Veröffentlichung deines eigenen Codes unter
der [MIT-Lizenz](LICENSE.MD) zu. Bei Sicherheitsproblemen gilt der
[vertrauliche Meldeweg](SECURITY.md).
