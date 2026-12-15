# Blackthink N6 – konsolidiertes Ursachenregister und offene Beweise
Stand: 15.12.2026, dokumentierter GitHub-Status bis ca. 16:30 MEZ.
Dokumentation auf isoliertem Branch; keine neue Engine-Suche, kein Training, keine Änderung an produktiven Optionen und kein Release. Das Register konsolidiert die unten verlinkten Originalberichte; es beansprucht nicht, jede historische Einzelvariante aller Repository-Branches inventarisiert zu haben.

## 1. Referenzen und zentrale Invariante

Die maßgebliche gepaarte RC1-Auswertung mit demselben Binary und ausschließlich unterschiedlicher EvalFile liefert 18/504 H256 und 24/504 H512 bei 25k Nodes. 15 nur-H512-grosse Fälle, neun nur-H256-grosse Fälle, neun gemeinsame. Der perfekte Oracle-Wähler, beschränkt auf die zwei tatsächlich beobachteten Züge, hätte mindestens neun Grobfehler und kann damit das Ziel <=8 nicht erreichen. Ein weiterer guter Zug ist zwingend für mindestens einen gemeinsamen Fall erforderlich, selbst wenn alle übrigen Netz-Dissense perfekt aufgelöst würden. Keine Oracle- oder Positionssonderfälle als Produktionslogik.

Original-Netztest mit eingefrorenem N5.1-Binary: H256 18/504 (25k), 16/504 (12ms), H512 25/504 bei beiden Budgets; nicht mit der späteren RC1-Zahl 24 verwechseln. H512 vs H256 im kontrollierten 426-Partien-SPRT: +52,6 Elo [27,4;78,3], H1 erreicht. H512 ist nicht insgesamt schwach, aber erfüllt das Entwicklungs-Qualitätsgate nicht.

Supplementärer identischer 500k-Judge, ursprüngliche Engine, andere Bewertungsbasis als offizielles Gate: H256/H512 23/29 (25k), 20/16 (100k), 11/4 (500k). Vier persistente H512-Fälle dort: 169,196,304,442. Das bestätigt Budgetabhängigkeit, jedoch nicht einen alleinigen Such-Bug; die Kategorien und Judge-Grenzen nicht vermischen. H512-Durchsatz in diesem Test ungefähr 85–87% von H256. Gleiches Fehlerbild bei zwei knappen Budgets schließt Ressourcenprobleme nicht aus.

Quellen: [gepaarter Netztest](https://github.com/Cola968/blackthink/commit/95c006e71689263a988187d33fe1419de4843fd7), [ursprünglicher Budgetvergleich](https://github.com/Cola968/blackthink/commit/dcabb367f01f0c101f8c20c615a5a302713a9cae).

## 2. Experimentregister – bereits beantwortet

| Bereich | Ergebnis | Entscheidung |
|---|---|---|
| H512 scratch 25M, WDL .25, QAT | Stärke +52.6 Elo, schlechteres 504-Gate | Nicht als fertiges N6 freigegeben |
| H256-Netzrollback bei RC1 | 24→18, 15 gerettet/9 neu, neun gemeinsame Fälle | Keine vollständige Lösung |
| Kleinerer Eval-Faktor .78 | dokumentiert 25→19 bei 25k, 24→20 bei 12ms auf damaligem gematchtem Lauf; andere Runs andere Baselines | Kein Qualitätsgate; keine erneute blind kalibrierte Skalierung |
| Durchsatz / Budget | H512 langsamer; viele Fehler bei mehr Knoten korrigierbar | Ressourcen-/Tiefenwirkung real, Ursache einzelner Fehler offen |
| Quiet ordering / History / Root oracle | 55/58 ausgewählte praktische Grobfehler mit ruhigem Referenzzug; oracle-first gewinnt einige Referenzen, versagt jedoch bei allen neun gemeinsamen Fällen bei 25k; bei älterem 500k-Versuch nur Fall 196 von vier gerettet | Ordering allein unzureichend, keine Oracle-Regeln |
| BadCaptOrder=2 | frühere 29 unbewertete Paare später nachbewertet: 24/504 offiziell bei RC1, keine Unbekannten; supplemental SF11 allein keine Freigabe | Nicht erneut als unbeantwortet darstellen |
| LMR Volltiefe / cap1 | 12/74 praktische Alpha-Überschreitungen je Arm; Volltiefe nur 5/74 endgültige Referenzwahlen im ursprünglichen Budget; Kosten teilweise 20x | Blanket no-LMR abgelehnt; Bound-Änderung ist kein finaler Rescue |
| Interne One-factor-Ablationen | RFP 7, LMR 5, TT 1 praktische Alpha-Crossings in 40 ausgewählten Events; NMP/Futility/main SEE/qSEE/qTT je 0 in diesem bedingten Sample; weitere Fälle zeigen SEE-Effekte | Keine globale Alleinursache; nicht auf alle Patzer extrapolieren |
| RFP-Margins 100/120, LMR Relief, Scale80/85, Kombinationen | 5778 Suchläufe plus 1966 Exact-alpha RootTieVerify-Suchen; jede Variante verfehlt bereits mit bekannten offiziellen Labels <=8 | Keine Wiederholung ohne neuen Mechanismus |
| RootTieVerify | nur zwei geänderte 25k-Züge, min. 24 offizielle Grobfehler | Nicht übernehmen |
| RFP Fork, Rückgabewert-Clipping, LegalVerify | einzelne falsche Cutoffs reproduziert; LegalVerify kostet zusätzliche Knoten, offizielles Minimum 24; Fork/Clipping-Lösungen verworfen | Kein allgemeiner Fix |
| Cross-net evaluator role | 5040 Läufe, Kontrollen exakt; H256 nur für H512-RFP/main-static reicht nicht, selbst bekannte Untergrenzen 20/15 | Kein Hybrid als Rettung ohne neuen Beweis |
| QSearch SEE off / Main SEE off | Fall 251 reproduzierbar gerettet; global SEEPrune=0: 24→26 bei 25k, 24→23 bei 12ms | Global deaktivieren verworfen |
| Negative checking captures in QSearch | breiter Guard rettet 251, neue Regression 62 | Zu breit |
| King-deflection-Guard (251) | exakt eine notwendige/hinreichende Site im Diagnoseexperiment (1206 Runs); offizieller 25k 24→23, 12ms unverändert; 800 Spiele −19.6 Elo [−34.3;−4.9], formal INCONCLUSIVE | Nicht angenommen |
| RFP-Threat-Guard | lokale falsche Fenster 442/466; breiter Guard rettet ausgewählte Fälle, erzeugt neue; strikter Guard ebenfalls Regressionen/unklare Paare | Nicht übernehmen |
| RFP-Promotion-Guard (13) | H512 24→23, H256 unverändert 18, keine neuen bekannten/keine offenen Paare in 25k-Screen | Noch keine 12ms-/SPRT-Abnahme; echte kleine Option für separat begründeten Follow-up |
| SEE-mate-in-two-Guard (149) | konkretes legales Matt in zwei bei SEE weggeschnitten; allgemeiner Guard rettet den freien 25k-Zug nicht | Kein Produktionsfix |
| qSEE dreifacher Eingriff (361) | nur gemeinsames Zulassen dreier konkreter Sites korrigiert den Rootzug; jeder Drop-one stellt alten Zug wieder her | Kausaler Zeuge, kein allgemeingültiger Guard |
| Output-Bucket / Tempo | 2193 Board-Evals, 487 unabhängige Replays; Head-Blend hätte 0/7 lokale falsche RFP-Cutoffs verhindert | Keine Evidenz für dominanten Bucket-Sprung |
| Akkumulator / SIMD | 2,271,499 Aufrufe, 0 Mismatches in 36 geprüften Suchen; Vergleich frisch 36/36 exakt | Grober Inferenzdefekt in getesteten Pfaden stark entkräftet, nicht universell bewiesen |
| Export/QAT/Checkpoint | best.pt und letzter Stand identische Gewichte; QAT-grid zu Integer max 1.0001 cp getestet; dieselben sieben statischen Fehlrankings float/grid/Integer | Nicht primär Export- oder Quantisierungsursache dieser Fälle |
| Raw static & nonselective d1–3 | bereits durchgeführt! H512 falsch in 7/15 H512-only raw-Paaren; H256 bevorzugt guten Zug in 11/15 raw und 14/15 d3; H512 8/15 raw und 9/15 d3 | Netzabhängiger Bias ohne heuristisches Pruning belegt, aber flache Suche keine Schachwahrheit |
| Vergleich d1–6 erzwungen | 107 quiet practical events: H256 Median −33→+10 cp, H512 −72→−35 cp; 59 vs 35 positive d6 | H512 rankt betrachtete Referenzen schlechter, forced selective scores sind keine exakten Minimax-Werte |
| Datensatz/WDL-Audit | 1,276,644/25,108,039 Vorzeichenwechsel bei .25, 168,902 mit >=100cp, 59,776 >=150cp; H512 +49.3% sampled Val-MAE gegen Teacher, aber .25-mixed MSE −14.2% | Objective-Konflikt bestätigt, nicht alle Labels falsch; Wirkung auf Patzer noch offen |
| Teacher / Gen-Provenienz | Kette/Hashes gebunden, ältere Soft-Spike-Labels mit variabler Suche und History; Replay-QC nur 512/362496 Spiele; Cold-Teacher-Proxy rankt gute Alternativen in 15 betrachteten Fällen höher | Kein Beweis ursprünglicher Teacher-Labels korrekt; Teacher-Qualität separat untersuchen |
| Holdout-Audit | 5 exakte/gespiegelte Modell-Key-Matches über alle Records, 1 gespiegelt im historischen 515 | Historischer 515 Vergleich, kein unberührter Holdout; neuer 600er-Split vorbereitet, noch nicht als unabhängige Qualitätsgate abgenommen |
| CorrHist N5.1 | −17.4 Elo [−34.6;−0.4], H0 erreicht | Alte Konfiguration abgelehnt; keine generelle Aussage über neue reliability-weighted Variante |
| Singular N5.1 | −5.7 Elo, 3 Zeitverluste, stoppte nach 61 Paaren, formal INCONCLUSIVE | Nicht übernehmen |
| Zeit-/Qualitätstest Guard | kleine Stellungstest-Effekte können Elo kosten | Spielstärke nicht aus Zahl geretteter Stellungen ableiten |
| Neue TT-/fractional-LMR-Diagnose | Codex korrigierte die NoTTCut- und NoLMR-Instrumentierung; zwei Host-Red/Green-Tests bestanden | Gültigkeit künftiger Ablationen verbessert; kein Produktions-Patzerfix; alte Ergebnisse auf betroffenen Pfaden kritisch lesen |

Quellen für Register: [selectivity screen](https://github.com/Cola968/blackthink/commit/cb87a3e5653c243e0f4cc4c59d575d154cc765f3), [RootTie](https://github.com/Cola968/blackthink/commit/bebf334bcb15ba5e7370ff77057775358c8ab67f), [interventionen](https://github.com/Cola968/blackthink/commit/6570b25743c9fb1fb0b99f7b0cc923f0adffa19d), [RFP-Replay](https://github.com/Cola968/blackthink/commit/f723033415f45487ebf00cde50950b8f1d1ad455), [LegalVerify/BadCapt final](https://github.com/Cola968/blackthink/commit/80ae0139fe9412767f0a800c5a63c0afc74ebc96), [Eval-role + raw](https://github.com/Cola968/blackthink/commit/97597c28fef5011a1cbab6aa259a7f0b4a0c44d8), [SEE witness](https://github.com/Cola968/blackthink/commit/e7c310cb109a840e597a1840655d54629ac3d0fa), [RFP threat](https://github.com/Cola968/blackthink/commit/9b59e32d809718cd743a630d283fd97ff9730dcf), [Promotion/Mate/361](https://github.com/Cola968/blackthink/commit/f63165ce5edd17dd1ca28f2c085e2297026bfe9b), [inference](https://github.com/Cola968/blackthink/commit/de626f1d3e281310ce0aa7660967f665e23ad285), [checkpoint](https://github.com/Cola968/blackthink/commit/addb71413aff9652081dbaf7abb4d5c3c26f8866), [actual pack](https://github.com/Cola968/blackthink/commit/0b596fb970930687efde82991bd4fb5236f7b0e4), [KD test](https://github.com/Cola968/blackthink/commit/fffd2c067c7485d4536c92f23953a4cbb4b7eae0), [diagnostic runtime tests](https://github.com/Cola968/blackthink/commit/990639957bfe4b4ccda71985a53f0aceb6664658).

## 3. Alle 24 offiziellen RC1 H512-Grobfehler bei 25k

IDs aus dem exakten gepaarten RC1-Bericht (nicht aus dem ursprünglichen 25-fehlerhaften Scratch-Test). "Statisch falsch" meint nur die relative gute-vs-schlechte Root-Kindbewertung, kein Beweis der vollständigen Fehlerkette. "Ablation rettet" meint bekannten guten Zug beim freien ursprünglichen 25k-Budget in mindestens einem diagnostischen Arm, nicht eine akzeptierte allgemeine Reparatur.

| ID | Gruppe | Beste vorhandene Evidenz | Fehlender Beweis |
|---:|---|---|---|
| 13 | nur H512 | RFP-Promotion-Guard rettet offiziell | 12ms, neuer Holdout, Stärke; keine Adoption |
| 138 | nur H512 | RFP-Threat-Ablation rettet, andere Regressionen | Erste ursächliche Site, schmaler allgemeiner Fix |
| 148 | nur H512 | Raw-Ranking negativ float/grid/int; kein rescue im 15er-Ablationsscreen | Welche Leaf-/Trainingsmerkmale erklären Ranking |
| 149 | nur H512 | SEE verwirft legales Matt-in-zwei; whitelist korrigiert forced score, nicht free root | Budgetwirksame allgemeine Reparatur |
| 180 | nur H512 | RFP-Threat-Ablation rettet, Regressionen anderswo | Einzel-Cutoff/Produktionswirkung |
| 211 | nur H512 | Raw-Ranking falsch; mindestens eine freie Ablation findet H256-Zug | Netz/Suche-Anteil kausal trennen |
| 295 | nur H512 | mindestens ein freier Ablationsarm findet H256-Zug | ursächliche Site und Regression |
| 302 | nur H512 | raw falsch; Threat-Guard rettet, Regressionen | eval-/pruning-Interaktion |
| 312 | nur H512 | raw falsch, kein rescue im 15er-Screen | Leaf-Wert und Generalisierung |
| 318 | nur H512 | Threat-Guard rettet, Regressionen | lokaler Zeuge, enger Fix |
| 348 | nur H512 | raw falsch, kein rescue im 15er-Screen | Leaf-Wert und Generalisierung |
| 361 | nur H512 | drei qSEE-Sites zusammen notwendig/hinreichend im Eingriff | generische, schnelle, nicht FEN-spezifische Regel |
| 396 | nur H512 | raw falsch, kein rescue im 15er-Screen | Endspiel-Eval/Tiefe/Pfad-Beweis |
| 416 | nur H512 | kein rescue im 15er-Screen | noch keine starke Einzelursache |
| 420 | nur H512 | raw falsch, kein rescue im 15er-Screen | Endspiel-Eval/Tiefe/Pfad-Beweis |
| 49 | beide | geringe interne Score-Differenz; d3-Alternative offiziell gross | akzeptablen dritten Zug finden; Root-Deutung |
| 169 | beide | forced Evaluationsproblem/Tiefe, RFP-off alterswahl, 500k persistent | konkrete erste divergende Site/Leaf, nicht Root allein |
| 196 | beide | forced schlechter bei kleinem Budget, Root-first bei 500k rettet | unter Originalbudget gute Zugwahl ohne Oracle |
| 209 | beide | forced-/Tiefenproblem, g5d2 offiziell nongross | erste interne Divergenz oder Bewertungsfehler |
| 212 | beide | geringe Score-Differenz, zwei dritte Kandidaten nongross | stabiler Root-Wert und Tiefe |
| 251 | beide | exakte notwendige/hinreichende qSEE-Site, SF19 bestätigt Rettung | alternative allgemeine, spielstärkeneutrale Lösung; KD-Guard nicht übernommen |
| 442 | beide | forced schlechter bis tief; falsches RFP-Fenster nachgewiesen; 500k persistent | RFP-Witness bis freie Rootwahl im Originalbudget reparieren |
| 466 | beide | forced guter Zug besser bei 25k, frei erst bei größerer Suche; falsche RFP-Fenster | Selektions-/Bound-/Budgetinteraktion |
| 467 | beide | forced-/Tiefenproblem, pure d3-Kandidat gross | erste schlechte Site/Leaf und guter dritter Zug |

Quellen: [exakte IDs](https://github.com/Cola968/blackthink/commit/95c006e71689263a988187d33fe1419de4843fd7), [15-only-Intervention](https://github.com/Cola968/blackthink/commit/f63165ce5edd17dd1ca28f2c085e2297026bfe9b), [float/grid/int](https://github.com/Cola968/blackthink/commit/addb71413aff9652081dbaf7abb4d5c3c26f8866), [official common9](https://github.com/Cola968/blackthink/commit/39496b80c6b5ac6dbda1017e9f61889576cb691d), [500k Root-first](https://github.com/Cola968/blackthink/commit/a066804d29872d0ee16c9dba9157c396c2f3db7e). Case 304 ist persistent in der früheren supplementären 500k-Suite, nicht Teil dieser 24 RC1-Liste.

## 4. Offene Fragen, priorisiert (keine Wiederholung der geschlossenen Tests)

P0. **Verbindliche Messgrundlage**. 504-Suite-Bytehash-Mismatch im Claude-Hosttest, frühere abweichende Hashes und andere Judge-/Engine-Versionen prüfen; canonical ordered (index,FEN,reference,judge config) identity über alte/neue Dateien nachweisen. Unterschiede der Dateirepräsentation nicht als andere FENs interpretieren. Die ablationen NoTTCut/NoLMR korrigiert prüfen, default-off parity vs exact parent, Suchabbruch und completed-iteration-vs-total-node accounting. Kein zusammengeworfener Pool aus SF11 und SF19; unbekannte neue Move-Labels nicht als richtige Züge zählen.

P1. **Trainings-A/B wirklich abschließen**. Claude hat 99.713 menschliche Ausgangsstellungen ausgewählt (89.920/9.793 vor Label-Filter), 600 noch nicht adjudizierte neue Holdout-Positionen. Freigabe für CPU/GPU dokumentiert 16:20; sechs N5.1-Prozesse 16:27 beobachtet, Kommandozeilen nicht verfügbar; tatsächlicher Labelzähler/Abschluss noch nicht veröffentlicht. Beide Arme auf identischem neuen Pack, seed, H256->H512-Init, freeze, QAT, steps, anchor, nur WDL-Lambda 0 vs .25. Beide gemeinsamen Verlustmetriken, absolute Eval-Ranking-Metriken, 504 beide Budgets, 515 Vergleich, neuen versiegelten Holdout, NPS/Time-to-depth, SPRT. Mindestens drei Referenzen: unverändertes H256, ursprüngliches H512, beide neuen Arms. Kleiner Pilot kann negativ sein, ohne die Hypothese zu widerlegen; guarde fehlendes Lernen/zu wenige Steps. Er isoliert Lambda auf neuer residualer/human Rezeptur, nicht alle historischen Scratch-Faktoren. Kein neues Training auf altem Selfplay ohne separate explizite Genehmigung. Keine Änderung der Gates nach Beobachtung.

P2. **Teacher-Qualität separat**. Originale tatsächliche Labels per Replay bei gleicher Historie/Optionen/variablem Budget prüfen; repräsentative Stichprobe nach Label-Conflict, Materialphase und Eval-Gap stratifizieren. Vergleiche eigene Teacher 40k/100k/500k und unabhängigen Judge nur zur Prüfung. Alte Proxy-15-Paar-Ranking ist unzureichend; ein gewonnenes SPRT beweist keine Labelkorrektheit. WDL-Vorzeichenkonflikte können sogar sinnvolle Korrektur von Teacher-Irrtümern sein. Prüfe ob data coverage/quiet defence/ending label errors anhalten. Nicht Testfälle trainieren.

P3. **Zuerst die neun gemeinsamen Fehler**. Keine Netzwahl allein kann <=8 erreichen. Nach CPU-Handoff: sechs geplante Root-first Gegenversuche an predeclared Fällen nur als Diagnose, keine Wiederholung der bereits erledigten neun common-25k Läufe ohne neue Fragestellung. Priorität auf 442/169 (persistent), 466 (selection/false RFP), 361/149 als bewiesene lokale Search-Zeugen, 13 separat auf Time/Strength wenn Ressource verfügbar. Exact-prefix replay, erste divergende interne Entscheidung halting, legal erreichte FEN+history+alpha/beta/depth+bound, eine gezielte Intervention und matched control bis zum originalen Root-Budget; bei fehlendem mechanistischem Zusammenhang zurückstufen. Kein FEN-Whitelist-Fix. Fall 251 ist als Einzelmechanismus bereits geklärt, nicht nochmals beweisen; KD-Guard als Produktionslösung verworfen.

P4. **Eval-/Horizon-/Daten-Trennung in den verbleibenden H512-only Fällen**. Die Raw-Ranking-Messung existiert bereits. 148,312,348,396,420 sind fünf raw-falsche Fälle ohne Rescue in diesem Ablationsscreen; 416 ohne Rescue aber kein belegtes raw-Negativranking. Suchtiefe, Blätter und Modelloutputs im identischen Baum vergleichen, nicht einfach wieder globale NNUE-Skalierung. Prüfe terminale/mate/repetition/rule50-Korrektheit in tatsächlich erreichten kritischen Pfaden, TT cold/warm, abgebrochene Iterationen, PVS-Re-Search und Bound-Provenienz falls Trace innere Score-Widersprüche zeigt. Nicht voraussetzen, dass diese Mechanismen defekt sind. Tiefe-0/d1–3 exakte Diagnostik bereits durchgeführt, kein Wiederholen als fehlendes E1.

P5. **Geschwindigkeit / Qualität getrennt**. H512 kann bei identischen Nodes und Zeit unterschiedliche Kosten haben. Originale NPS-Differenz quantifiziert; nach neuem Modell/Guard auf frischem Windows-Release-Build erneut messen. Neuer Netzwerk-Dissens als Prädiktor einer unabhängigen Miss-Klasse ist noch nicht validiert; vorhandene Cross-role-Netzversuche sind kein Anlass für pauschale Hybrid-Heuristik. Falls erwogen, predeclared calibration und sealed test, NPS-Kosten, keine bekannte-FEN-Sonderbehandlung.

P6. **Generalisierung und Spielstärke**. 504 seit Tagen als Dev-Set verwendet, daher Auswahlbias; 515 hat ein gespiegeltes Modell-Key-Match, kein pristine holdout. Neue 600er-Suite stammt aus separatem PGN-Tail; source-review automated, fehlende Dev-Trajectory-Metadaten dokumentieren; human accounts nicht zweifelsfrei verifiziert. Original-Judge/Definition einfrieren, neue Alternativen unabhängig bewerten, Vorhersage des Patzers ausserhalb der Devsuite prüfen, Severity/Verlustschwellen berichten. Gepaarter echter Zeittest; unentschiedener SPRT kein Pass. Das Ziel ist bewusst <=8/504 bei beiden Budgets, aber garantiert weder keine Live-Patzer noch eine bestimmte Elo.

## 5. Arbeitsentscheidung

Keine weiteren allgemeinen RFP/LMR/SEE/Scale-Sweeps, kein neuer 25M-Scratch-Lauf ohne kontrollierte Evidenz. Es gibt mindestens zwei nachgewiesene unterschiedliche Mechanismen: die WDL-Zielarithmetik und lokal kausal reproduzierbare selektive Suchentscheidungen. Die erste ist keine nachgewiesene alleinige Ursache der 24 Patzer, die zweite beweist nicht automatisch eine stärkere Produktionsregel. Der Reparaturfortschritt wird an offiziellen, budgetgleichen geretteten/neuen Fällen + generalisierender und spielstärkeerhaltender Validierung gemessen, nicht an der Anzahl Diagnose-Suchen.

Aktuell keine neue Version freigegeben. Keep old engine/net stable; keine Lichess-Umstellung.

Aktuelle Koordination: [human selection](https://github.com/Cola968/blackthink/commit/ccec1566a3579611e95d7989d1a227357f6157a7), [owner-approved CPU/GPU handoff](https://github.com/Cola968/blackthink/commit/38ed330d9589fe82ca4b9bfb810bc97fb2d48057), [Codex CPU observation](https://github.com/Cola968/blackthink/commit/a2092f44ae8c18498bb0ee2dba6328388967a130).

## 6. Nachtrag 16:47 MEZ: Root-first Gegenversuch und Source-Provenienz

Codex meldet sechs vorab festgelegte 25k-Fälle (138,149,251,396,13,464), 1T/128MB, exakt 25,000 tatsächlich zurückgegebene Nodes je Run, H512 Normal-versus-Trace-Parität auf sechs Fällen, 163 ausgelöste Referenz-first-Ereignisse. H512: kein dokumentierter Rescue; 149 ändert Zug zu e6c4, die übrigen bleiben gleich. **Kein RC1-Kausalbeweis:** Nach dem Test wurden abweichende search.cpp/search.hpp-Hashes zwischen lokalem diag-src und dem exakten Clone 2507ef6 festgestellt. Source-Mismatch macht die Übertragung auf RC1 ungültig. Vor einer weiteren Suchmessung das Instrument auf den exakten Source portieren bzw. passendes Binary/Source-Paar nachweisen, Hashes vor dem Experiment, nicht danach, protokollieren. In der H256-Zeile 149 steht a1e1 -> e6h3; a1e1 ist im ursprünglichen 15-only-Register der bestätigte gute Zug. Die textliche Bezeichnung 'rescued' ist daher ohne unabhängiges Judge-Verdikt bzw. klare Referenzdefinition nicht als offizieller Rescue zu zählen. Keine neue Modell- oder Release-Aussage. CPU wurde wieder an Claude zurückgegeben.

Quellen: [Codex-Diagnose mit Source-Caveat](https://github.com/Cola968/blackthink/commit/83e67d1605367b09560a17b7da177342fc913e58), [exakte 15-only-Fälle](https://github.com/Cola968/blackthink/commit/f63165ce5edd17dd1ca28f2c085e2297026bfe9b), [CPU handoff](https://github.com/Cola968/blackthink/commit/f021d3910fc8e07d315bf56a8844a0ccf062dc21).

Präzisierung der gemeinsamen Diagnose: Die Wechselwirkung Bewertung/Suchselektivität ist an konkreten Fällen belegt; eine Rangfolge ihrer Beiträge über alle 24 Fälle ist nicht quantitativ bewiesen. WDL-Vorzeichenumkehr beweist nicht insbesondere eine Verschlechterung ruhiger Verteidigungszüge oder Endspiele; dazu braucht es nach Kategorien getrennte A/B-Chess-Metriken. Lokale SEE-/RFP-Fehler sind reale Mechanismen, nicht automatisch bloße Symptome eines Trainingsproblems. Das Netz beeinflusst die Suche zur Laufzeit; die Suche beeinflusst spätere Trainingslabels/-daten, aber verändert während eines normalen Engine-Suchlaufs keine Gewichte.
