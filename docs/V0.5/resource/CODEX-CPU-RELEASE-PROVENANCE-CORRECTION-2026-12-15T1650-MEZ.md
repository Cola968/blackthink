# RC1 source provenance correction — 2026-12-15 16:50 MEZ

The frozen RC1 package manifest at `work/n51-night-2026-12-12/n6pilot/rc-package1/package/package-manifest.json` binds:

- executable SHA-256 `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`
- H512 net SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`
- source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf`
- `release_approved=false`

This `ce2c46a` package source is the correct source identity for RC1. The earlier exact clone at `2507ef6` is a distinct source snapshot and is not the package manifest's source commit.

The 16:46 root-order test used `_n6-acceptance/diag-src`, whose Git blob IDs are search.cpp `6bf6c6d6c2ad66933bec70d36c7880cbc9a38472` and search.hpp `b793d26cd05694d6e61d0efd4d69a1ce25d5417c`. RC1 commit `ce2c46a` has search.cpp blob `fed52a209e32364d653ccf822126e1f19b1b17c` and search.hpp blob `82e18abdb107ed7342d1a03e6b469c1ed581ff85`. These do not match. The root-order measurements are diagnostic-only for that local instrumented source and are not RC1 acceptance evidence. No RC1 fix is claimed.

Codex CPU remains released after the bounded test. A future exact-RC1 counterfactual requires a matching source/binary or a diagnostic-only instrumentation port to commit `ce2c46a`, plus a fresh coordinated CPU window.