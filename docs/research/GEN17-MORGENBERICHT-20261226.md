# GEN17 – Morgenbericht 26.12. (Teil Claude, Stand 09:06 MEZ)

**Ergebnis: Seit gestern ist kein Kandidat nachweislich stärker geworden. Referenz bleiben Gen13 und MAX-A2.** Keine Default-, Main- oder Champion-Änderung, Kosten 0 €.

## Suchtests (MAX-A2/Gen13, 95-%-Intervalle)
| Kandidat | Test | Elo | Urteil |
|---|---|---|---|
| ProbCut | 20k Knoten, 2 Screens | +2,0 / −0,2 | kein Gewinn |
| LowPlyHist | 20k Knoten, gepoolt | −5,1 [−13,1; +2,9] | nicht belegt |
| ContHist4 | 20k Knoten, gepoolt | +5,2 [−2,8; +13,2] | nicht belegt |
| LmrCut | 20k Knoten, gepoolt | −2,9 [−10,9; +5,2] | nicht belegt |
| NMPEvalR=200 | 20k Knoten, gepoolt | −3,3 [−11,2; +4,6] | nicht belegt |
| LmrCutoffCnt | 10+0.1, 1200 Paare | +2,0 [−5,7; +9,8] | **nicht bestätigt** (Screen +22,3 bei 30k, Standardoptionen) |
| LmrTTNoisy | Screen 30k, 1500 Paare | +10,1 [+1,9; +18,3] | Zeittest (1200 Paare) läuft, Ende ca. 10:45 MEZ |
| NodeTM=1 | 10+0.1, 3850 Paare | noch keines | läuft: 2300 Paare, 0 Zeitüberschreitungen, Ende ca. 16:30 MEZ, kein Zwischenentscheid |

CounterMove, ContSkipNull und Cont4 sind nicht gemessen (night14 abgebrochen, Harness-Fehler behoben).

## Netze und Daten
- Kein neues Training und keine neuen Lehrerdaten auf Claude-Seite: ohne dokumentierten PASS auf freigegebene IDs (Owner-Auftrag) wird nicht trainiert. Damit auch kein neues BNN und kein H512-Pilot.
- AVG3: nichts gemessen. Rückkehrpaket (tools/avg3/intake.py, docs/research/avg3-return/PLAN.md) liegt bereit; der von Ram gemeldete Hänger im UCI-Smoke ist behoben (Gesamt-Zeitlimit, Ladebestätigung, 3 Stub-Tests bestanden, cc8245c9).

## Ram (Stand laut #57, 02:57 MEZ; von Claude nicht nachgeprüft)
- Historische Daten auf Herkunft und Legalität geprüft (u. a. 1.794.831 verknüpfte Zeilen in Klasse 9); ausdrücklich keine Trainingsfreigabe, keine Elo.
- E103: Basistest FAIL (erwartete Knotenzahl 34018, gemessen 34256), kein Kandidatenbau. Laut Ram braucht eine Änderung des Stop-Gates die ausdrückliche Zustimmung des Owners.
- E098: Quellen-Gate BLOCK (seltene Stellungsklassen unter Minimum).

## Ressourcen und Artefakte
- Zwei 4-CPU-Cloud-Container (Claude, Such-Agent), keine GPU, PC aus.
- NodeTM-Skript tools/gen17/night16.sh; Zustandssicherung Branch claude/research-nets-20261224, gen17/scale-states/nodetm3.jsonl.gz.
- LmrCutoffCnt: Branch claude/search-agent-20261225 (b46b945e). LmrTTNoisy: claude/search-agent-ttnoisy-20261226.

## Offen
1. LmrTTNoisy-Ergebnis (ca. 10:45 MEZ).
2. NodeTM-Ergebnis (ca. 16:30 MEZ); bestätigt nur, wenn das Intervall über null liegt.
3. Nur zeitbestätigte Kandidaten werden kombiniert, einzeln und gemeinsam, ohne Elo zu addieren.
4. Nächster Bericht 27.12. morgens.

## Nachtrag 10:36 MEZ
LmrTTNoisy **nicht bestätigt**: 10+0.1, 1200 Paare, W/D/L 410/1615/375, Elo +5,1 [-2,5; +12,6], 0 Zeitüberschreitungen (claude/search-agent-ttnoisy-20261226, 977b07be; #57-Kommentar 8089855655). Bleibt aus; der Such-Agent hat keine laufenden Jobs.

## Nachtrag 16:35 MEZ
NodeTM=1 **nicht bestätigt**: 10+0.1, 3850 Paare / 7700 Partien, W/D/L 1518/4751/1431, Penta [58, 806, 2044, 875, 67], Elo +3,9 [-0,2; +8,1], Remisquote 61,7 %, 0 Zeitüberschreitungen. Vorab festgelegtes Kriterium (Intervall über null) knapp verfehlt; keine Verlängerung. Bleibt aus, nur für die spätere lokale Prüfung vorgemerkt, RESEARCH_ONLY. Damit läuft auf Claude-Seite kein Test mehr.
