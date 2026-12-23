# Fernüberwachung vom Smartphone

Stand 23.12.2026. Vergleich und Empfehlung; **nichts eingerichtet**. Angaben zu fremden Diensten sind nicht online geprüft.

## Anforderungen
Privat, nur Besitzer; keine öffentlichen Statusdaten, keine Veröffentlichung; kein Upload von Projektdaten an Dritte ohne Freigabe; keine Adminrechte; nur lesen, keine Fernsteuerung.

**Folgerung:** Zugriff von unterwegs geht nicht ganz ohne Vermittler. Er braucht entweder die Freigabe für einen Drittdienst oder eine Netzwerkinstallation, die in der Regel Adminrechte verlangt.

## Vergleich

| Option | Unterwegs | Admin | Dritte sehen Daten | Bewertung |
|---|---|---|---|---|
| A. Statusdatei im eigenen privaten Cloud-Ordner (z. B. OneDrive), Handy-App mit 2FA | ja | nein, falls Client schon eingerichtet (nicht geprüft) | Anbieter | **empfohlen, mit Freigabe** |
| B. Claude-Fernzugriff auf die Sitzung / Claude-App | ja | vermutlich nein | Anbieter, Sitzungsinhalte | kann steuern, mehr als nötig; braucht laufende Sitzung |
| C. E-Mail oder Messenger-Bot | ja | nein | Anbieter | braucht Token/Zugangsdaten auf dem PC |
| D. Öffentlicher Push-Dienst, öffentliche Seite, Tunnel | ja | teils | potenziell jeder | **ausgeschlossen** |
| E. Privates Git-Repository | ja | nein | Anbieter | Sichtbarkeit prüfen; Verlauf bleibt dauerhaft; Verwechslung mit Projekt-Push |
| F. Lokale Leseseite nur im Heimnetz | nein | Firewall-Freigabe meist ja | nein | nur zu Hause |
| G. Privates VPN (Tailscale/WireGuard) + Leseseite | ja | ja (Installation) | Vermittlungsmetadaten | sauber, aber gegen die Vorgabe |
| H. Fernsteuerung (RDP, Chrome Remote Desktop) | ja | meist ja | je nach Dienst | Vollzugriff, ausgeschlossen |

## Empfehlung
**Option A, sobald der Besitzer den Anbieter ausdrücklich freigibt.** Bis dahin keine Fernüberwachung, nur lokale `STATUS.md`.

Entwurf:
- Ein kleiner Schreiber erzeugt alle 10 min **eine** Textdatei aus einer festen Feldliste (Positivliste) und überschreibt sie:
  Zeitstempel, Gesamtzustand (läuft/angehalten/GPU-Sperre), Jobs erledigt/offen/fehlgeschlagen, Name und Laufzeit des aktiven Jobs, GPU-Temperatur, freie Platte, freier RAM.
- **Nicht** enthalten: Netze, Stellungen, Partien, Logauszüge, Pfade, Benutzer- oder Rechnernamen, Zugangsdaten, Spielstärkezahlen.
- Quelle: `gen2-run\autopilot\state.json`; getrennt vom Autopiloten, ein Fehler beim Schreiben darf keinen Job berühren.
- Nur ausgehend; kein offener Port, keine Befehle vom Handy.
- Ablage in einem nicht geteilten Ordner, keine Freigabelinks; 2FA auf dem Konto.
- **Ausfallerkennung:** Zeitstempel älter als 30 min bedeutet PC aus, abgemeldet, Sync hängt oder Schreiber tot. Es gibt keinen aktiven Alarm; der Besitzer schaut selbst nach.

## Entscheidungen des Besitzers
1. Drittanbieter ja/nein, welcher?
2. Feldliste so freigeben?
3. Falls kein Drittanbieter: einmalige Admin-Installation eines VPN (G) durch ihn selbst, oder Verzicht?
