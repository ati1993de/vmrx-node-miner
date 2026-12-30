# VMRX Node & Miner · 0.1.5

[English guide](README.en.md) · **Desktop-Oberfläche für Windows x64 und Linux x64** · [Releases](https://github.com/ati1993de/vmrx-node-miner/releases) · [VMRX Core](https://github.com/ati1993de/vmrx-core) · [Wallet-Details](WALLET_GUIDE.md) · [Sicherheit](SECURITY.md)

> **Nur die Oberfläche.** Diese Version enthält weder Node noch Wallet-Dienst. Windows blockierte bei der lokalen Prüfung das Windows-Archiv 0.1.3 als Virus oder potenziell unerwünschte Software. Ursache ungeklärt. Schutz aktiv lassen, blockierte Dateien nicht ausführen. Die Wallet ist experimentell und nicht unabhängig auditiert. Echte Zahlungen und die Wiederherstellung der Gründer-Wallet sind ungeklärt. Keine größeren Beträge einsetzen.

## Neu in 0.1.5

- Deutsch/Englisch direkt im Kopfbereich umschalten; Node, Mining und Wallet bleiben unverändert geöffnet.
- Übersicht mit Zielhöhe, verbleibenden Blöcken, ein-/ausgehenden Peers, letztem Prüfzeitpunkt und klarer Empfehlung.
- Mining-Schaltfläche gesperrt, bis der lokale VMRX-Mainnet-Genesis, Peers und Sync bestätigt sind. Nur GUI, keine automatische Installation oder Mining-Aktivierung.
- Wallet-Guthaben und verfügbarer Betrag getrennt, Scan-Höhe, Bestätigungen, Empfangsadresse kopieren und ausdrückliche Versandbestätigung.
- Grafischer Selbsttest ohne Node, Mining oder Wallet-RPC: `VMRX-Node-Miner --self-test`.

## Installation und Update

1. Bisheriges Mining beenden, Wallet sichern und schließen, Wallet-Dienst und eigenen Node stoppen. Alte Datenordner und Sicherungen aufbewahren. Niemals einen Seed zum Aktualisieren eingeben.
2. Unter Releases das **GUI**-Archiv und SHA256SUMS laden. Im Download-Ordner die Prüfsumme berechnen und vollständig vergleichen. Bei Abweichung abbrechen. Die Prüfsumme bestätigt die Übereinstimmung mit dem Download, keine Sicherheitsprüfung.
   - Windows PowerShell · `Get-FileHash VMRX-GUI-0.1.5-windows-x64.zip -Algorithm SHA256`
   - Linux · `sha256sum VMRX-GUI-0.1.5-linux-x64.tar.gz`
3. In einen neuen Ordner entpacken. Windows per Doppelklick auf **VMRX-Node-Miner.exe** starten. Unter Linux im grafischen Desktop `./VMRX-Node-Miner` ausführen. Kein Installer, keine automatische Migration.
4. Eine separat geprüfte, kompatible VMRX-Installation ist erforderlich. Ein laufender lokaler Node wird über Port 29781 erkannt. Alternativ unter **Node → Auswählen** die Datei **vmrxd.exe** oder **vmrxd** wählen. Nur VMRX-Daten verwenden. Standardordner ist `.vmrx-node` im Benutzerverzeichnis. Abweichende Pfade nach jedem Start erneut prüfen.

## Vom ersten Start zum Mining

1. **Node → Node starten**. In der Übersicht auf mindestens einen Peer und „Synchron“ warten. Höhe mit einer unabhängigen VMRX-Quelle abgleichen. Der Balken zeigt nur den vom Node gemeldeten Fortschritt.
2. **Wallet (Beta)** ist optional. Bei vorhandener geprüfter Adresse direkt zu Schritt 4 gehen. Sonst einen separat geprüften VMRX-Dienst `vmrx-wallet-rpc` bzw. `vmrx-wallet-rpc.exe` auswählen. Wallet-Ordner prüfen und **Dienst starten**. Unter **Neu** einen Dateinamen und ein eigenes Passwort mit mindestens 12 Zeichen vergeben. Bestehende Wallets über **Öffnen** mit dem bisherigen Namen laden.
3. **Seed anzeigen** nur privat und offline. Wörter in Reihenfolge auf Papier sichern. **Dateien sichern** in einen separaten leeren Ordner. **Schließen → Wiederherstellen** offline mit neuem Namen, Originaladresse und Höhe 0 testen. Bei abweichender Adresse sofort aufhören. Seed, Passwort und Schlüsseldateien niemandem geben.
4. **Adresse für Mining übernehmen** oder eigene geprüfte VMRX-Adresse unter **CPU-Mining** eingeben. Mit einem Thread anfangen. **Mining starten**, vollständige Adresse kontrollieren und bestätigen. CPU-Last, Wärme und Stromverbrauch beobachten.
5. **Mining stoppen** betrifft alle Miner des verbundenen Nodes. Wallet schließen, Dienst stoppen und unter **Node → Eigenen Node stoppen** beenden. Externe Nodes werden separat verwaltet.

## Wenn etwas nicht funktioniert

| Anzeige | Was hilft |
| --- | --- |
| Offline / 10061 | Programm und RPC-Port prüfen. Nach dem Start kurz warten, dann im Datenordner vmrx-node.log ansehen. |
| 0 Peers | Internet und Peer-Feld prüfen. Leer bedeutet Isolation. 100 % ohne Peers reicht nicht. |
| BUSY | Synchronisierung abwarten. Die Übersicht fragt alle fünf Sekunden nach. |
| Kein Wallet-Dienst | VMRX-Wallet-RPC separat erforderlich. Node-Port prüfen und lokalen Port 29882 freihalten. |
| Strich bei Hashrate | Kein Messwert verfügbar. Vor erneutem Start den Mining-Status prüfen. |

## Entwicklung

Python 3.12 mit Tk verwenden. In einer virtuellen Umgebung `python -m pip install -r requirements-build.txt`, dann `python -m unittest discover -s tests` und `python app.py`. Die Build-Skripte unter scripts erzeugen die Oberfläche separat.

## Actual VMRX block rewards (Core consensus)

VMRX does **not** pay a fixed 0.6 VMRX per mined block. The native Core calculates a **declining, supply-dependent RandomX mining subsidy** (roughly 35 VMRX at the beginning of mainnet), with **0.6 VMRX only as the later tail-emission floor**. There are no scheduled Bitcoin-like reward halvings and no fixed maximum supply.

**Historic block 1** has an explicitly disclosed one-time **200,000 VMRX founder premine** plus **35.184304979968 VMRX** ordinary subsidy, totaling **200,035.184304979968 VMRX** in that block. After the premine, the theoretical unpenalized base subsidy for block 2 is **34.802768144669 VMRX**. Subsequent rewards vary with cumulative emission, possible block-weight penalties and transaction fees. Coinbase outputs mature after **60 blocks**. **The desktop GUI does not set reward policy**; the consensus Core and actual on-chain block header are authoritative.

Source: [VMRX Core README](https://github.com/ati1993de/vmrx-core#block-rewards-and-emission--important-clarification) · [Verified reward formula and premine](https://github.com/ati1993de/vmrx-core/blob/main/docs/EMISSION.md).

## Branding

The 1,254 × 1,254 original owner-approved PNG logos have been processed to remove only edge-connected black backdrops. The PNGs now have real transparent alpha (verified in the separate branding CI). GitHub READMEs and the Tk/Windows icon use the same `assets/vmrx-logo.png` so images retain transparency on light and dark backgrounds.


The desktop icon, header, README and release project imagery are derived from the **owner-provided** `assets/vmrx-logo.png`. Other supplied graphics are stored under [`assets/branding/`](assets/ASSETS.md). Placeholder draft icons are not used by this version.

## License

Respect the repository license and all upstream third-party notices; the VMRX daemon is maintained separately under the Core repository.
