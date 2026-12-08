# Blackthink N3 Morgenbericht

Stand: 2026-12-09T00:08:56+01:00

## Datensatz und Trainingslauf

- Verwendete Produktionsdaten unverändert weiterverwendet; keine Datengenerierung erneut gestartet.
- Gemischter Pack: 4.500.000 Trainings- und 507.576 Validierungspositionen; Manifest SHA-256 `0a0c2270e5d781216080cdd3679085aa3540f3e526afeeef186debf7b5ffb4d7`.
- D1–D6: **PASS**.
- D1_pack_verified_no_split_overlap: PASS
- D2_no_opening_position_in_train: PASS
- D3_labels_sane: PASS
- D4_weak_buckets_reported_not_failed: PASS
- D5_no_duplicates: PASS
- D6_side_to_move_balance: PASS
- Training: BT-A1 H128, QAT, N2-Warmstart SHA-256 `7d01900a1006fa772528d4e3db160a233dc79b1f8791ea72d822fd27f4881caf`, WDL λ=0, Batch 16384, 40 Epochen, 10.960 Schritte, CUDA RTX 4070, Torch 2.15.0+cu132.
- End-Validierungsverlust: 0.0015921816848988224; bester exportierter Checkpoint nach 9316 Schritten.
- Exportnetz SHA-256 `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`; 6/6 Engine-Kreuzprüfungen stimmen exakt; Export-Fidelitäts-Maximum 1.0001423358917236 cp.
- QAT-PTQ-Mittelabweichung 8.386344037628584 cp (nicht bindender Grenzwert ohne QAT; QAT war aktiviert).

## Spielstärkemessung gegen eingefrorenes N2

Ein Engine-Binary, nur `EvalFile` unterscheidet N3 und N2; farbgetauschte Opening-Paare, SPRT H0=0/H1=+20 Elo, α=β=0,05, keine Forfeits erwartet. Elo ist **relativ zu N2**, keine absolute Elo-Kalibrierung.

| Bedingung | W/D/L (N3) | ΔElo | 95%-KI | SPRT |
|---|---:|---:|---:|---|
| Pilot 2.000 Knoten | 30/7/3 | +284.9 | [+198.3, +417.5] | H1 accepted (PASS) at pair 20 (LLR +5.64); contiguous pairs 20, finished pairs 20 |
| 2.000 Knoten | 125/39/36 | +166.2 | [+122.8, +215.1] | H1 accepted (PASS) at pair 52 (LLR +3.07); contiguous pairs 100, finished pairs 100 |
| 5.000 Knoten | 120/55/25 | +179.5 | [+136.8, +227.7] | H1 accepted (PASS) at pair 37 (LLR +2.99); contiguous pairs 100, finished pairs 100 |
| 3+0,03 | 60/35/5 | +214.8 | [+161.9, +278.6] | H1 accepted (PASS) at pair 21 (LLR +3.11); contiguous pairs 50, finished pairs 50 |
| 10+0,1 | 60/34/6 | +209.9 | [+162.7, +265.3] | H1 accepted (PASS) at pair 20 (LLR +5.57); contiguous pairs 50, finished pairs 50 |

Opening-, State- und PGN-Dateien liegen im Produktionsarchiv. Match-States und PGNs sind gehasht in `MORNING-REPORT.json`.

## Lichess

- Eine bestehende Bot-Instanz war aktiv; ein laufendes Spiel wurde im Supervisor-Log beobachtet.
- Konfigurierte Herausforderungstypen: `unreadable`. Beobachtete letzte Suchaktivität: `2026-12-09 00:08:18`.
- Keine zweite Instanz gestartet und keine Konfiguration während der Partie geändert. Der 10+0,1-Test lief parallel, daher wurde der Lichess-Betrieb nicht umgestellt.

## Reproduzierbarkeit

- N2-Netz SHA-256 `9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22`; N3-Netz SHA-256 `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`.
- Release-Engine SHA-256 `a3655012e875f553e51e3ed30c1f12cc19e801da92e12354202d59991a439d53`; Training-Konfiguration `config.json` und Packmanifest im Archiv gesichert.
- Pipeline-Log: `n3-overnight-pipeline.log`; Zustandscheckpoint: `n3-overnight-pipeline-state.json`.
