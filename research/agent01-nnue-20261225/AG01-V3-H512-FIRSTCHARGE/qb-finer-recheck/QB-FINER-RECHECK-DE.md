# QB128 / QB256: E096 Aggregate-Recheck, DEFER statt Wiederholung

**Nur bereits vorhandene Aggregate/Quelltext gelesen**, keine neue Tensor-/Checkpoint-/BNN-Materialisierung, Engine oder Spiel. Kein weiterer Format- oder Trainingskandidat vorgeschlagen. 0€, PC aus.

## Vorarbeit beantwortet die technische Frage bereits

[AG06 P1](https://github.com/Cola968/blackthink/commit/cc1c51ee50faf86c711e6797002e2d4d68b64e30) beweist neutralen Ausgangspunkt durch `w1'=k*w1`, `b1'=k*b1`, `D'=k*D`; QA255, H512, FT/B0 unverändert, identische Integer-Division/Clamp für jede Position. Gen13 max |w1|=100, |b1|=259287; QB128 neutral x2 (200/518574), QB256 x4 (400/1037148). Bereits echte synthetische Tests 8192 neutral +8195 AVX2/scalar, Parser1/26 negatives; alter Loader lehnt neuen Grid ab, neuer direct32/int64-reduce Kernel nötig (alter int16 c*w würde überlaufen). **Keine** tatsächliche Format-/Runtime-NPS-Freigabe. Das ist keine neue Hypothese und wird nicht erneut implementiert.

Wichtiger: [AG06 QB128 R2 Verdict](https://github.com/Cola968/blackthink/blob/d9161fca5d98f083f12bfca72bbc63c22d58a4f1/research/agent06-engine-research-20261225/QB128-VERDICT-DE.md) hat die vier echten E071-Q64-Floatcheckpoints bereits virtuell mit QB128 inferiert (496 identische Dev-Zeilen, 493 vorhandene 200k-Ref; keine neue Labels/Modelle). Neutral x2 exact 496/496 pro Netz. Alle 313–361 veränderten Ausgaben positiv, +6.30…+9.97cp mittlerer Effekt, **88.58–92.94%** des quadratischen Effekts aus Materialbucket-Mittel. Raw MAE nur −.781…−1.000cp, centered −.078…−.273cp, Ranking-Sign praktisch unverändert und uneinheitlich. 80k gegenüber 20k weiterhin schlechter (+.325/+.511cp raw). Expliziter STOP für QB128-Training/Integration und QB256-Experimente, keine Elo. Virtuelle feinere E071 W1-Auflösung allein verschiebt überwiegend Common-Mode.

## Neue deterministische E096-Deduktion aus bereits gemessenen Aggregaten

`aggregate_bounds.py` liest nur SHA-gepinnte vorhandene Aggregates, keine Gewichte/Raw-Zeilen: `E096-DIAGNOSTIC-AGGREGATE.json` SHA864f5c64…; `QB128-VIRTUAL-INFERENCE.json` SHA2354d8e3…; E058 Screen SUMMARY SHA f3330e89…. Auf E096 alle vier finalen Q64-Heads `0/8192` integer Änderungen vs Gen13, aber bereits gemessener finaler W1-Rundungsrest `r=QB64*float_w1 - q64`: signed mean +.1825…+.1884 coarse grid, abs mean .1877….1927, p50(abs) .1853….1904, p95(abs) .3584….3631, max(abs)<.488. Plain float vs integer mean abs71.38…74.12cp (signed fast gleich), tatsächliches QAT-grid parity max≤1.001cp. Das ist **kein Exportfehler**. Zwischen genau gepaarten Teacherarmen statischer Integer-Differenzeffekt nur ~4.06/4.15cp, W1-float mean abs diff .0130/.0133 coarse grid; raw 40-vs-20 MAE −.123/−.115, 40-vs-Gen13 +2.531/+2.500cp (bestehende Dev Gates FAIL). Keine Aussage, dass einzelne W1-Schwellen den Teacher-Differenzterm tatsächlich tragen.

Mathematisch: k=2 oder4, nearest ties-even, `k*q64` gerade, daher hypothetisches fine-grid offset `round(k*r)`. Nichtnull sicher wenn |r|>0.5/k, negatives offset erfordert −r≥0.5/k. Negative L1-Masse direkt aus Summary `N*(mean_abs-mean)/2`. p95>.25 garantiert mindestens410 crossing weights bei QB128; p50>.125 bei QB256 mindestens4096. Konservative negative Obergrenze `ceil(negative_mass/threshold)`; positive Untergrenze = garantierte crossings minus diese. Das ist **kein tatsächlicher Quantisierungslauf**, nur robuste aus Aggregaten ableitbare Gewichtszählungsgrenze. Ties werden defensiv gezählt, kein Inferenzscore/Positionseffekt folgt mathematisch aus dem Vorzeichen eines Gewicht-Counts.

| E096 Arm | QB128 min positive | max negative | min positive share unter changed | QB256 min positive | max negative | min share |
|---|---:|---:|---:|---:|---:|---:|
|79/20k|325|85|79.3%|3926|170|95.85%|
|79/40k|336|74|81.95%|3949|147|96.41%|
|83/20k|328|82|80.0%|3933|163|96.02%|
|83/40k|338|72|82.44%|3953|143|96.51%|

**E058** Output LR 2x änderte tatsächlich 117/106 W1-Ints (beide Seeds, Uniform 0) und brachte dennoch keinen bestätigten Gewinn; 384 raw games insgesamt, strict gegen Uniform Seed79 −20.87 CI[−70.44,+20.87], Seed83 −32.67 CI[−65.92,−10.86]; gegen Gen13 beide CIs umfassen0. Keine erneute LR-Lotterie. Aggregate-Recheck liefert neue konservative Warnung auf E096: finer head allein kann viele latente überwiegend positive Schwellen öffnen, nicht aber garantieren, dass positionsspezifische Information gelernt wurde. Die tatsächliche AG06 virtuelle E071-Inferenz ist hierfür stärkeres negatives Indiz als diese rein algebraische Grenze.

**Entscheidung:** technische Machbarkeit neutral QB128 bereits beantwortet, Verbesserungshypothese derzeit nicht unterstützt. Kein neues QB128/256 Build, Export, Trainings- oder LR-Test. Nach tatsächlich neuer unabhängiger positionsbezogener Signalhypothese und deren positivem Beleg kann Koordinator den bestehenden AG06 one-variable plan neu bewerten, mit separate fresh paired gate und exklusiver NPS/TC. Keine zusätzliche neue Hypothese forcieren, kein Ranking oder Champion. Aktueller Differential-/Quarantäne-Pfad bleibt unabhängig, ursprünglicher QB64 unverändert.
