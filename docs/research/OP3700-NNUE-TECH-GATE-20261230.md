# Operation 3700 — CPU technology gate (30 Dec 10:33 CET)

CPU-only PyTorch 2.8.0+cpu installed from official CPU wheel index in isolated Dot Cloud directory; no CUDA allocation, no local PC, €0. Exact G3 trainer ZIP materialized; train_a4.py SHA256 2d951c66721de76aa951d7999e051ce248298f921e7c1136c7122064c75d4a11. Actual torch.load(weights_only=True) verified both final EMA step 12948 and full step12000 checkpoint containing nine AdamW states all step12000. No optimizer resumed.

Actual synthetic-only tests EXIT0 on CPU6:
- P0: independent token multiset parity, empty bags, zero-init base output bit equality, finite extra gradient.
- P0-Lite: 10 late-L1 descriptor parity, exact zero-init output, finite extra gradient.
- KZ-Lite: 52 synthetic positions decoder vs chess oracle, base feature tensors bit-equal, zero-initialized base output bit-equal, finite gradient. No optimizer step, no real labels used. KZ test source 00fa1f572fc04deb54057c807e0508d215fec8dc.

Actual export-only of the owner's pinned EMA into the unchanged base and three feature architectures: raw unpermuted control BTN4 SHA1620aa2f7268b7ae927c5315cbdf6478760abca22cfb92f99a1dfd071e40c485. Each extended payload was exactly the unchanged control bytes plus its zero rows, verified bytewise (the deployed G3-E04 has a separately proven neuron permutation):

| Arm | Added bytes | SHA256 |
|---|---:|---|
| P0 BTP0 | 36,864 | b4655a9067a979ba332548f8980e10929d115093ab5fb33a08490a1d0702abc3 |
| P0-Lite BTPL | 21,504 | c86e09d370dd762eac2ed4017fd3a88c1bac96e15c7589964a732b6d17866498 |
| KZ-Lite BTK1 | 18,432 | d411e29b9eeb969dae5e164ec96b501da0e8cb2af5dfd5c771c2e0988d17fcbe |

P0-Lite frozen G3 binary SHA6ab5331b3032cdeffed0c67eced19f2e3d393136b59585a2f4aff763d9cfa297; six legal depth5 zero scores/nodes/PV exactly preserved; nonzero bounded rows cache recomputation verified, corrupt/truncated/out-of-range rejection. 18 paired 200k synthetic probes, score/nodes/move parity: weighted wall NPS677257→650414 (-3.96%), median ratio0.98367. This is noisy synthetic cost, not gameplay. KZ-Lite forced zero-feature path median paired1.0125 CI[0.99807,1.05085], no proof speedup. P0 H768-only fused still −8.36% weighted synthetic; prioritize KZ and P0-Lite for later isolated pilots.

No network training occurred. Only the existing checkpoint export-only conversion and artificial untrained networks were used. Historical PGNs/Dec23 and full release holdout data not proven; calibration playon updates and new research EVAL_ONLY trajectories still require union. ALL production data remain quarantine; no adoption or Champion. GPU account displays 29h53m free quota, no session started. No public artifacts, no main changes.