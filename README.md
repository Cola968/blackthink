# Blackthink N4 verified network handoff

This branch provides the independently accepted N4 network and the matching local Windows engine build.

- Network: `network/A2-mat-h256-scratch.bnn`
- Network SHA-256: `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1`
- Engine build: `engine/blackthink-n4.exe`
- Engine binary SHA-256: `355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3`
- Compatible source commit: [c3faecf19740557668f902b92b8e998c373313f8](https://github.com/Cola968/blackthink/commit/c3faecf19740557668f902b92b8e998c373313f8)
- Architecture/configuration: `config/config.json` and `manifest/n4-freeze.json`
- Acceptance evidence: `docs/N4-ACCEPTANCE-2026-12-10.md`; export report and training metrics are in `reports/`.

Architecture: BT-A2, hidden 256, king buckets, material output buckets, SCReLU, QAT enabled, WDL loss 0, batch 16384, 40 epochs, seed 2, scratch training. The frozen manifest carries dataset provenance and hashes for all released artifacts.

The model is hosted in this branch for research and replication. It does not change `main`.