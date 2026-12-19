# Blackthink N6 v0.6 Preview — installation (draft)

## Windows GUI setup

1. Extract the final archive to a new folder.
2. Keep `blackthink.exe` and `blackthink.bnn` side by side.
3. In the chess GUI, add an engine and select `blackthink.exe`.
4. Leave `EvalFile` empty to use the adjacent packaged network. If the GUI cannot find it, select `blackthink.bnn` explicitly.
5. Keep `Threads=1`, `Hash=16`, and `Ponder=false` for the published preview defaults until the exact package has passed the multi-thread and clock tests.

Do not rename the network independently of the instructions in the final package. If the GUI reports a network-load or UCI error, save its log and return to the previous engine binary.

## Linux

Linux installation instructions are intentionally withheld until a Linux build and runtime dependency audit have actually passed. Do not use the Windows binary through compatibility layers as evidence of Linux support.

## Troubleshooting

- If the engine does not reach `uciok` or `readyok`, capture the complete GUI log and stop using that binary.
- A missing or invalid NNUE file must fail visibly and safely. The planned integration tests for this behavior have not run yet.
- Do not use this private preview for rated online games until the owner authorizes a deployment.
