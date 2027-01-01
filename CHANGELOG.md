# Änderungen

## Noch nicht veröffentlicht

### Movies

- Movie of the Night erweitert die Filmliste um AT, CH, US, GB, CA und AU.
  Im Ausland zeigt Movies nur Angebote mit bestätigter deutscher Tonspur.
  Deutsche Digitalstarts funktionieren weiterhin allein mit TMDB.
- `[p]movies preview` prüft die noch ungemeldeten Starts im aktuellen Kanal,
  ohne den 15-Uhr-Lauf zu verbrauchen. `[p]movies status` zeigt den Stand
  der Zusatz-API. Auch leere Tagesprüfungen erscheinen im Log.
- Movie of the Night erhält bei Verbindungsproblemen einen zweiten Versuch.
  Ein einzelner Abbruch blockiert die übrigen Auslandsangebote nicht mehr.
  Die Vorschau kennzeichnet unvollständige Ergebnisse und protokolliert die Fehlerart.
- Neuer [Movies-Cog](docs/MOVIES.md) mit deutschen Digitalstarts, Plattformen
  nach Angebotsart, Postern, Genre, Laufzeit, FSK, Trailern und optionaler
  IMDb-Bewertung über OMDb.
- Filmlisten erscheinen in einer Nachricht ohne Blätterbuttons. Lange Listen
  wechseln in eine kompakte Ansicht. Bei Bedarf enthält der Post die vollständige
  `Filmliste.txt`. `[p]movies test` zeigt die ganze Wochenliste als Vorschau.
- Movies prüft täglich um 15:00 Uhr Berliner Zeit und veröffentlicht bei
  Treffern einmalig die Tagesliste. Einrichtung und Reload lösen keine
  Prüfung aus. `[p]movies check` zeigt jetzt nur den Status an.
  Tagesposts sind anfangs ausgeschaltet.
- Deployment und optionaler Reload unterstützen `movies`. Die separat auf
  Unraid abgelegte Kopie von `auto_reload.py` bei Bedarf aktualisieren.

### Umstieg von v0.2

- Red lädt jetzt die Pakete `expenses` und `memes`. Alte Einzeldateien entladen
  und aus dem Suchpfad nehmen. Die [README](README.MD) beschreibt die Einrichtung.
- Expenses verwendet den Kanal des Befehlsaufrufs. Tagesposts von
  Memes sind zunächst deaktiviert. Wechsle früher verwendete Reddit-Secrets,
  da der alte Cog sie in der Konsole ausgab.

### Expenses

- Vergleich, Spieltabelle, Zeitverlauf und Einzelansicht in einer wechselbaren
  Discord-Nachricht.
- Alle mit Zugriff auf den Kanalverlauf können den Bericht 30 Minuten ab
  Versand gemeinsam durchblättern. Der Bot verwendet kürzlich gezeigte
  Seiten erneut und fasst schnelle Seitenwechsel zusammen.
- Exakte Cent-Beträge, mehrere Einträge pro Nachricht, vollständiger Zeitraum
  und nach Discord-ID getrennte Personen. Kalendertage richten sich nach Berlin.
- Vereinheitlichte Schreibweisen, Tippfehlererkennung und manuelle Spielaliase.

### Memes und Betrieb

- `[p]memeapi` öffnet die Reddit-Einrichtung und Reds Formular für weitere
  Dienste. Änderungen an Reds Reddit-Zugang greifen ohne Neustart.
  `REDDIT_*` und bisherige Docker-Variablen bleiben als Alternative nutzbar.
- Verweise auf Reddit-Originale mit Urheberangabe, optionaler Tagespost um
  21 Uhr Berliner Zeit und auf eigene Meme-Links beschränkte Moderation.
- GitHub Actions mit Tests vor der Veröffentlichung, Wiederherstellung der
  vorherigen Version und optionalem lokalem Reload auf Unraid.
- CI und Deployment funktionieren mit der GitHub-Einstellung „Nur lokale
  Actions“. Der NAS-Runner gleicht den aktuellen Stand von `main` mit der
  getesteten Commit-ID ab.

## v0.2

Fehlerkorrekturen am ursprünglichen CS50-Projekt.

## v0.1

Erste Version mit Expenses und Memes.
