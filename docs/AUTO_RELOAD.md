# Cogs nach dem Deployment automatisch laden

Optional kann Unraid jede Minute prüfen, ob GitHub Actions eine neue Version
bereitgestellt hat. Der [Helfer](../scripts/auto_reload.py) läuft per
[docker exec](https://docs.docker.com/reference/cli/docker/container/exec/)
im Red-Container. Der Runner hat dabei weder Zugriff auf den Docker-Socket
noch auf Reds RPC-Schnittstelle. Für den manuellen Weg genügt weiterhin
`[p]reload expenses`.

## Einmalige Einrichtung

1. Schließe das [Deployment](DEPLOYMENT.md) ab. Prüfe, dass Red
   `/red-cogs/live/.revision` lesen kann und der manuelle Reload funktioniert.
2. **Isoliere den Red-Container.** Verwende ein eigenes Docker-Netzwerk oder
   den Bridge-Modus. Vermeide Host-Netzwerk und gemeinsam genutzte
   Netzwerk-Namespaces. Veröffentliche Port 6133 weder über Docker noch über
   einen Proxy. [Red RPC](https://docs.discord.red/en/stable/framework_rpc.html)
   erlaubt weitreichende Bot-Steuerung ohne Anmeldung. Alle Prozesse und Cogs
   im Container müssen vertrauenswürdig sein.
3. Ergänze `--rpc` bei den **Red-Startargumenten** deines Images und starte
   Red einmal neu. Lass den Standardport 6133 eingestellt. Der Helfer
   spricht ausschließlich `127.0.0.1` im Container an.
4. Kopiere die geprüfte Datei [auto_reload.py](../scripts/auto_reload.py)
   einmalig nach `/mnt/user/appdata/red-cog-admin/auto_reload.py` auf dem
   NAS. Sorge dafür, dass nur die Administration diesen Pfad ändern kann.
   Halte ihn außerhalb des Runner-Mounts und öffentlicher Freigaben.
   Prüfe und aktualisiere diese Kopie bei Änderungen am Helfer separat.
5. Lege in **Unraid → Settings → User Scripts** ein Skript an. Passe
   `redbot` an den Containernamen und `python` an Reds Python-Interpreter
   an. Er braucht Python 3.11 oder neuer mit `aiohttp` und Schreibzugriff
   auf das private Container-Verzeichnis `/tmp`.

```bash
#!/bin/bash
exec docker exec -i redbot python -P - expenses \
  < /mnt/user/appdata/red-cog-admin/auto_reload.py
```

Nenne nur die gewünschten Pakete, z. B. `expenses movies` oder `expenses memes movies`.
Für [Movies](MOVIES.md) braucht der Helfer die aktuelle Paketliste. Aktualisiere
bei einer älteren Installation auch die separat abgelegte Kopie von `auto_reload.py`.
Beachte die [Voraussetzungen für Memes](MEMES.md). Red lädt auch
zuvor entladene Cogs. Führe das Skript einmal mit **Run Script** aus und
prüfe die Ausgabe mit der Commit-ID. Wähle danach **Custom** mit
`* * * * *`. Ein einziger Zeitplan pro Container genügt.

## Verhalten und Fehlersuche

- Der Helfer speichert Commit-ID und Cog-Auswahl nach Erfolg in
  `/tmp/red-cogs-reload.state`. Ohne Änderung, bei fehlender Revision oder
  parallel laufendem Helfer bleibt er still. Nach dem Verlust dieser Datei,
  etwa bei einer Container-Neuerstellung, lädt er einmal erneut.
- Red entlädt die Cogs vor dem Laden. Bei einem Fehler kann ein Cog vorerst
  fehlen. Nach einem Timeout (40 Sekunden), einer unvollständigen Antwort oder
  einem Versionswechsel während des Ladens versucht es der nächste Lauf erneut.
  Prüfe die Logs in User Scripts und Red. GitHub Actions bestätigt nur das
  Kopieren. Bei wiederholten Fehlern pausiere den Zeitplan und prüfe den
  manuellen Reload sowie gegebenenfalls das [Rollback](DEPLOYMENT.md).
- Die RPC-Schnittstelle ist vorläufig. Der Helfer verwendet
  `CORE__RELOAD` mit dem Parameter `pkg_names`, getestet mit Red 3.5.26.
  Prüfe die Funktion nach Red-Updates. Zum Abschalten deaktiviere das
  User Script, entferne `--rpc` und starte Red neu.
