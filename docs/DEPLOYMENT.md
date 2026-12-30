# Red-Cogs auf Unraid aktualisieren

Ein Push auf `main` startet die [Tests](../.github/workflows/ci.yml) auf GitHub.
Bei Erfolg kopiert [Deploy to Unraid](../.github/workflows/deploy.yml) die drei
Pakete ins Appdata-Verzeichnis. Danach genügt in Discord `[p]reload expenses`.
Wenn du alle Cogs nutzt, gib `[p]reload expenses memes movies` ein.
`[p]` steht für dein Red-Präfix.

Die Einstellung **Nur lokale Actions** kann aktiv bleiben. Beide Workflows
nutzen Shell-Befehle und fordern mit `permissions: {}` keine Rechte für
`GITHUB_TOKEN` an. Git lädt den öffentlichen Quellcode über HTTPS. Ein PAT zur
Runner-Registrierung gehört weder in die Workflows noch in den Git-Abruf.
Nur der GitHub-Runner installiert Python-Pakete für die Tests. Auf Unraid
genügen die unten genannten lokalen Werkzeuge.

## 1. Zugriff auf den Runner begrenzen

**Dieses Repository ist öffentlich.** Wer dem Runner Befehle geben kann,
kann auch Code in Red einschleusen. GitHub [warnt vor Self-hosted Runnern
für öffentliche Repositories](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners).
Labels, die Variable weiter unten und ein `if` im Workflow schützen nicht vor
anderen Workflows, die denselben Runner anfordern.

- Für eine stärkere Trennung kannst du den Runner einem separaten, privaten
  Deployment-Repository zuordnen. Das erfordert einen eigenen, kontrollierten
  Übergang der geprüften Version. Der mitgelieferte Workflow ist auf dieses
  öffentliche Repository und den anonymen Git-Abruf zugeschnitten.
- Für den öffentlichen Betrieb schränke den Runner **vor der Registrierung**
  ein. Falls verfügbar, erlaube der [Runner-Gruppe](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access)
  nur diesen Workflow auf dem geschützten Branch
  `imoDDomi/CS50_Final_Project_Discord_Bot/.github/workflows/deploy.yml@refs/heads/main`.
  Alternativ begrenze über aktive [Actions-Richtlinien](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution)
  **alle** Workflows auf vertrauenswürdige Personen und die Ereignisse
  `push` und `workflow_dispatch`. Die Workflows starten keine Tests für Pull Requests.
  Wenn keine zuverlässige Zugriffsbeschränkung möglich ist, nutze das private Setup.
- Schütze `main` vor ungeprüften Änderungen und prüfe besonders Änderungen an
  Workflows, Abhängigkeiten und dem [Deployment-Skript](../scripts/deploy.py).
  Betreibe den Runner ohne privilegierten Modus, Docker-Socket, Bot-Token
  oder Zugriff auf die übrigen NAS-Freigaben. Beschränke seinen Netzwerkzugriff.

## 2. Zwei Container mit demselben Verzeichnis verbinden

Lege ein leeres Unterverzeichnis in Appdata an. Öffne in Unraid für jeden
Container **Docker → Edit** und ergänze die folgenden
[Pfadzuordnungen](https://docs.unraid.net/unraid-os/using-unraid-to/run-docker-containers/managing-and-customizing-containers/).
Passe nur den Host-Pfad an dein System an.

| Container | Beispiel auf dem NAS | Container-Pfad | Zugriffsmodus |
| --- | --- | --- | --- |
| GitHub Actions Runner | `/mnt/user/appdata/redbot/custom-cogs` | `/red-cogs` | Read/Write |
| Red-DiscordBot | `/mnt/user/appdata/redbot/custom-cogs` | `/red-cogs` | Read Only |

Der Runner-Benutzer braucht Schreibrechte in genau diesem Unterverzeichnis.
Red braucht Leserechte und Zugriff auf die Verzeichnisse. Behalte Reds bisherige
Datenablage bei. Binde den übergeordneten Ordner wie gezeigt ein, weil der
Workflow bei jedem Update das Unterverzeichnis `live` austauscht.

## 3. GitHub Actions einschalten

1. Nutze einen aktuellen Linux-Runner mit Bash, Git, `mktemp`, Python 3.11
   oder neuer (`python3`) und `mountpoint` aus `util-linux`. In der Runner-Konsole
   sollten `python3 --version`, `mountpoint /red-cogs` und `test -w /red-cogs`
   erfolgreich sein.
2. Registriere den Runner nach Anleitung deines Images über **Settings → Actions
   → Runners**. Ergänze das [Label](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/apply-labels)
   `unraid-red` und behalte `self-hosted` und `linux` bei.
3. Begrenze das Environment `unraid` unter **Settings → Environments** auf
   den Branch `main`. Behalte die separate Einschränkung für alle Workflows
   aus Schritt 1 bei. Die Auswahl erlaubter Actions regelt nur, welche
   Bausteine ein Workflow verwenden darf.
4. Lege unter **Settings → Secrets and variables → Actions → Variables**
   die Repository-Variable `UNRAID_DEPLOY_ENABLED` mit dem Wert `true` an.
   Der Workflow benötigt keine eigenen Secrets.
5. Starte unter **Actions → Deploy to Unraid → Run workflow** einen Lauf für
   `main` oder pushe auf `main`. Prüfe danach im Red-Container
   `cat /red-cogs/live/.revision`. Die Ausgabe muss der vollständigen Commit-ID
   des getesteten Stands entsprechen.

## 4. In Red laden

Installiere die benötigten Pakete einmalig **in Red** wie in der
[README](../README.MD) beschrieben. Beim Kopieren über einen lokalen Cog-Pfad
installiert Red die Abhängigkeiten aus `info.json` nicht automatisch.
Entlade gegebenenfalls die alten Einzeldateien mit ihren bisherigen Namen
und sichere sie außerhalb der Suchpfade. Prüfe mit `[p]paths`, ob gleichnamige
Pakete bereits an anderer Stelle installiert sind.

Führe dann als Bot-Owner in Discord diese Befehle aus.

```text
[p]addpath /red-cogs/live
[p]cogs
[p]load expenses
```

Starte `[p]compare` direkt im gewünschten Kanal. Für [Movies](MOVIES.md)
genügt bei vorhandener Pfadeinrichtung `[p]load movies`. Lade Memes bei Bedarf
mit `[p]load memes`, sobald die [Voraussetzungen](../THIRD_PARTY_NOTICES.md)
erfüllt sind. Nach späteren Updates genügt [reload](https://docs.discord.red/en/stable/cog_guides/core.html#reload).
Red lädt dabei auch zuvor inaktive Cogs, nenne also nur die gewünschten Pakete.
Optional kannst du das [automatische Neuladen](AUTO_RELOAD.md) einrichten.

## Wiederherstellung und Fehlersuche

Das Skript bereitet alle drei Pakete samt Metadaten und Lizenzhinweisen auf dem
Ziel-Dateisystem vor. Es verschiebt den bisherigen Stand nach `previous`
und benennt den vorbereiteten Stand in `live` um. Während der beiden Schritte
kann `live` kurz fehlen. Bei einem Fehler beim zweiten Umbenennen stellt das
Skript den bisherigen Stand wieder her. Nach einem Abbruch zwischen beiden
Schritten holt der nächste Lauf das nach. Ein identischer Lauf behält das Backup.

### Rollback

Nimm den fehlerhaften Commit auf `main` per `git revert` zurück
und pushe die Korrektur. Für die sofortige Rückkehr vor Ort pausiere Deployments
und ggf. den automatischen Reload, prüfe `previous/.revision`, benenne `live`
in einen freien Sicherungsnamen und `previous` in `live` um. Lade die betroffenen
Cogs neu. Aktualisiere anschließend auch `main`. Red-Konfiguration und installierte
Bibliotheken gehören nicht zum Code-Backup.

### Häufige Fehler

| Symptom | Prüfung |
| --- | --- |
| Tests brechen beim Einrichten von Python ab | Prüfe, ob das [Ubuntu-Runner-Image](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md) noch Python 3.11 im Toolcache enthält. |
| Git-Abruf schlägt fehl | Beide Runner brauchen HTTPS-Zugriff auf GitHub. Der Abruf setzt ein öffentliches Repository voraus. |
| Job übersprungen | CI erfolgreich, Branch `main`, Repository kein Fork und Variable exakt `true`? Ein veralteter Lauf mit abweichender Commit-ID kopiert nichts. |
| Job wartet | Ist der Runner online und hat er alle drei Labels? Sind Gruppen- und Richtlinienfreigaben korrekt? |
| `Unmanaged` oder `Locally modified` | Sichere lokale Änderungen außerhalb von `live` und `previous`. Der Workflow bricht vor dem Überschreiben unbekannter oder geänderter Inhalte ab. Prüfe den Read-Only-Mount, damit Red keine `__pycache__`-Ordner anlegt. |
| Red findet den Cog nicht | Prüfe beide Mounts und [Reds Suchpfade](https://docs.discord.red/en/stable/cog_guides/cog_manager_ui.html#paths). Der Container-Pfad muss auf den Elternordner der Pakete zeigen. |
| `ModuleNotFoundError` | Prüfe die Abhängigkeiten des Cogs im Red-Container, insbesondere nach Änderungen der Requirements. |
