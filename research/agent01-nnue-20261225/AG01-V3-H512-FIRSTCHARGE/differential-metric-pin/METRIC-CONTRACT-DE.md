# Differential probability target: explizite Metrik vor jeder neuen Fresh-Referenz

**Status: Nur Präregistrierungspräzisierung und synthetische Tests; keine Freigabe.** Kein actual Panel, keine neuen Suchen, keine Daten-/Modell-/Trainingsänderung. E098 Source-Lease unangetastet. Claude-Review, AG07-Provenienzprüfung und eigene Koordinator-Lease bleiben Pflicht.

## Welche vorhandenen Messungen unterscheiden sich?

- AG01 `audit_e096.py` bei [a69d500b69283952525a1d4c87ba02dd10afbd7f](https://github.com/Cola968/blackthink/commit/a69d500b69283952525a1d4c87ba02dd10afbd7f): `error(a,b)` berechnet `sigmoid_mse` aus **beiden** Scores mit numerischem Clip ±10000 cp und Skala400; es clippt sie nicht auf ±1000. Daher die dokumentierte historische Gen13-Baseline .015150 und 40k-Schüler .014424/.014413 auf denselben bereits verwendeten 716 Referenzen. `ref_clipped` ist eine separate Metrik; dort wurde die Referenz explizit geclippt, nicht die Prediction.
- AG06 `analyze.py` bei [d9161fca5d98f083f12bfca72bbc63c22d58a4f1](https://github.com/Cola968/blackthink/tree/d9161fca5d98f083f12bfca72bbc63c22d58a4f1/research/agent06-engine-research-20261225/e097-distill-diagnosis) definiert `sig(a)=1/(1+exp(-clip(a,-1000,1000)/400))`, **Prediction und Referenz** werden zu ±1000 cp gesättigt. Daher retrospektive Gen13 .014006; 20k .013276 gegen 40k .013324. Keine arithmetische Vergleichbarkeit mit .015150 und keine neue Rechnung auf den 716.
- Die bestehende Differential-Hypothese behält explizit die **AG01-audit-Konvention** für beide Non-worse-Gates bei; keine nachträgliche Metrikselektion anhand beobachteter neuer Ergebnisse. AG06 wird parallel präzise benannt nur als Diagnose, niemals Gate-Rettung. Die ±10000 cp sind der bereits im originalen Code verwendete numerische Cap der Sigmoid-Berechnung, nicht Begrenzung des raw cp MAE. Beide Quellen sind gleiche dev-Referenz, keine unabhängige Evidenz.

## Festes Target und Metriken

`S01(x)=sigmoid(clip(x,-10000,10000)/400)`; `S06(x)=sigmoid(clip(x,-1000,1000)/400)`; `Tclip(x)=clip(x,-1000,1000)`. Für jede vorher zugelassene Position (exact integer BNN static `g`, exact own raw 20k `t20`, 40k `t40`, 200k reference `r`):

```
u = S01(g) + S01(Tclip(t40)) - S01(Tclip(t20))
p* = clamp(u, 1e-6, 1-1e-6)
m = 400 * ln(p*/(1-p*))
D_raw = |m-r| - |g-r|
D_sig01 = (S01(m)-S01(r))^2 - (S01(g)-S01(r))^2
D_sig06 = (S06(m)-S06(r))^2 - (S06(g)-S06(r))^2  # diagnostic only
```

Dies ist genau die festgelegte `differential_target.py`-Formel/Operationsreihenfolge (Datei SHA256 `ffd1ab769a37ab3acb125b974ae6edc89f4b0a3e049312cbfe22a91769dfe397`). `m` ist nur der hypothetische algebraische Score für die Machbarkeitsprüfung, **kein playbarer Net-Score** und nie Trainingsziel oder Modelldelta. `S01(m)` entspricht `p*` bis Floatarithmetik; die Grenze impliziert ±5526.2038 cp. TRAIN unverändert probability-only MSE mit unclipped Gen13 static außer diesem numerischen Cap, clipped Teacher-Eingängen und bound; keine Änderung von LR, Seeds, QAT, Exposures, Architektur, Daten oder Optimizer. Das raw-MAE benutzt raw und weder ±1000 noch ±10000, auch am Bound. Kein zusätzlicher Koeffizient.

## Exakter algebraischer Stop vor Training

- Vor jeder numerischen Auswertung >=512 unabhängige, neue, exakte, game-disjoint und canonical/fullpath-freie Referenzen, maximal eine je Game, fest vor Modell-/Labelergebnissen; alle gemeinsamen exact 20k/40k/200k IDs samt originaler legaler Historie/Nodes und unabhängigem Refreeze. Keine 716 oder anderen gesehenen E087/E096/E097 Dev-Zeilen, keine bekannten historischen Sperren ignorieren. `ids`/`games`-Eindeutigkeit im Helfer ist nur ein lokaler mathematischer Check und **ersetzt keine** AG07-Prüfung.
- `mean(D_raw) <= -1.0 cp`, paired one-game bootstrap upper95 **strictly <0**, **und** `mean(D_sig01) <= 0`. Ohne Toleranz, keine Rundung oder Subgruppen-Rettung. Verwende die unveränderte E096 Bootstrap-Konvention aus `matched_dev_gate.py`: Random(74141), 4000 gleichlange game-level draws mit Replacement, `statistics.mean`, sortiert, zero-based indices 99 und 3899. Freeze gemeinsame Reihenfolge/IDs. Gate ist rein hypothetische algebraic feasibility, kein Training oder Elo-Beweis; bei einem FAIL stoppen, nicht neue Referenz suchen oder Gate lockern. Unabhängige numerische FP-Parity bei realer Implementierung bindend.
- Nach einem eventual separaten, autorisierten Zweisezernlauf gelten **unverändert** beide Seed79/83 jeweils gegen exakt same-seed E096 absolute40k und zusätzlich Gen13, je `raw-MAE-delta <= -1cp`, `S01-MSE-delta <= 0`, changed rows `>=max(50,ceil(.1N))`, mean abs evaluation change `>=1cp`. Für jeden Kontrast pooled game-level bootstrap auf `(D_79+D_83)/2` je Game upper95 `<0`; kein Pooling zur Rettung eines fehlgeschlagenen Seeds. Q3 (full 2876 old Dev) max ≤1.1cp, C++ UCI 16/16 exact, actual final optimizer/BNN and receipt SHA, gleicher 712-step/91136-exposure Kontrollvergleich unverändert. Nur beide Kontraste positiv erlauben separate neue FN/TC-Entscheidung mit eigener Lease.

## Diagnosen (kein Gate)

Gesamt und vier disjunkte raw reference Magnitude-Strata: |r|<100, 100≤|r|<300, 300≤|r|<1000, |r|≥1000. Jeweils Count, **Summe** der row-wise raw/sig01/sig06 Deltas, Teacher clip-changed counts strict >1000, durch Clip identisch gewordene vorher verschiedene 20k/40k Labels, static/reference abs>1000 counts, tatsächliche `u<EPS`/`u>1-EPS` Clamp-Änderungen getrennt von `p*=EPS` bzw. `p*=1-EPS` Bound-Hits (auch exakte Gleichheit). Damit kein Vermischen von tail-driven gains und near-equal, keine neue Selektion. Summe der Beitragsstrata entspricht Gesamtdelta bis Floatnummerik. Optional phase/STM nur separat als Diagnose, niemals Gate-Override.

## Tatsächlich ausgeführte synthetische Prüfungen

`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -B differential_metric_contract.py` exit0, **17/17** (kein projectdata). Beispiel zwei synthetische Rows (base1000→pred1600, ref1600; base0→pred10, ref0): AG01 ΔMSE = −0.0016550532435887716, AG06 ΔMSE = +0.000019529215674915385. Die Konventionen können sogar die Richtung umdrehen. Ein 512er künstliches Upper-Clamp-Panel hat AG06 ΔMSE0, aber +3526.2038 cp raw-MAE und stoppt. Ein künstlicher Seed kann trotz günstiger pooled CI den unbewegten zweiten Seed nicht retten. Zusätzlich ausgeführt: 637 rein synthetische Cartesian-Kombinationen (13 base values -12000,-10000,-9000,-1800,-1000,-100,0,100,1000,1800,9000,10000,12000 und beide Teacher je -12000,-1000,-999,0,999,1000,12000) gegen lokalen SHA-gepinnten originalen NumPy `differential_target.py`: max abs probability diff **0**, max implied-logit cp diff **0**. Die synthetische FP-Parity ist kein actual Inputproof.

Artefakte: `differential_metric_contract.py` SHA256 `f5a6340d5c6c066ca2f23aad1ccd07b7ca56ce2f330fa3529f90967522746f24`, `SYNTHETIC-RECEIPT.json` SHA256 `012187a05808949687b769b60ba043458345a8dfbe57c1c7be774639f6a9da2d`. Kein weiterer Modelllauf, keine Datenübertragung oder Löschung. 0€, PC aus.
