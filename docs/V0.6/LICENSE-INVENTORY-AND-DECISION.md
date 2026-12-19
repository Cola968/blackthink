# v0.6 license and provenance inventory

**Status: BLOCKED pending owner decision and evidence.**

## Current inventory

| Component | Current evidence | Release status |
|---|---|---|
| Blackthink engine source | Root `LICENSE` is absent on the inspected RC branch; project license explicitly undecided | Cannot redistribute publicly until owner selects a license |
| C++20 / standard library / platform Threads | Standard toolchain interfaces in the source/build; final linked runtime composition needs the exact build manifest | Record compiler/runtime libraries and their licenses for the final binary |
| llvm-mingw static runtime | Existing package notice explicitly marks runtime provenance/license unverified | Obtain the exact distribution license inventory and include required notices |
| H512-A10W NNUE | Internal candidate; existing report says project data, but the complete source-data/license lineage is not in the package manifest | Verify training-data and export provenance before redistribution |
| Test tools / Python dependencies | Used only for build/test workflows; exact dependencies should be read from test setup and recorded in a lock/manifest | Not automatically part of the engine package, but their licenses still belong in repository notices |
| Third-party engine code or weights | No foreign engine source/weights are declared in the candidate report | Keep this assertion tied to an auditable source and network provenance review |

## Decision options for the owner

- **MIT**: short and permissive; broad reuse; minimal express patent language.
- **BSD-3-Clause**: similarly permissive, adds a non-endorsement clause.
- **Apache-2.0**: permissive with explicit patent grant and clearer contributor patent terms; requires preserving notices and including the license text.
- **GPL-3.0-or-later**: strong copyleft for redistributed derivative works; more restrictive for downstream engine integration and packaging.

**Recommendation for owner consideration:** if the goal is broad adoption of the independently written engine with explicit patent language, choose Apache-2.0 for source. Keep training datasets, network weights and generated artifacts under a separate documented policy rather than assuming the source license covers them. If maximum simplicity is preferred and patent terms are not a priority, MIT is a reasonable alternative. This is a recommendation only; no license file is added and no redistribution is approved.

Before any public release, the owner must decide the source license, network/data policy, whether static runtime notices are sufficient, and whether the binary can be redistributed under those terms.
