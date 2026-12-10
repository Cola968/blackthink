# Windows release configuration (prepared 2026-12-10, **not yet built on Windows**)

- Toolchain: MSYS2 MinGW-w64 (UCRT64), g++ with C++20. Script: `tools/windows/build_release.sh <version>`.
- Runtime dependencies: none beyond Windows system DLLs. `-static -static-libgcc -static-libstdc++ -pthread` links libstdc++, libgcc and winpthread into the exe. The script lists the DLL imports with `objdump -p`; only `KERNEL32.dll`, `msvcrt.dll`/`api-ms-win-crt-*` are acceptable.
- CPU features: AVX2 kernels use per-function `target("avx2")` with a run-time CPU check and a scalar fallback (see `src/nnue.cpp`), so a single binary runs on any x86-64 CPU. No `-march=native` (it would break other machines).
- Windows-specific code paths already in the source: `_aligned_malloc/_aligned_free` for the 64-byte aligned net buffers. No POSIX-only calls found in `src/`.
- Acceptance check on the Windows machine: `blackthink.exe bench 5` must print `Nodes searched: 55472`; `bench 8` 483,675; scalar and AVX2 must give identical nodes (`bench 6 <net> scalar`).
- Nets are not bundled (licence/training-run record in `LICENSES.md`); pass `setoption name EvalFile value C:\path\net.bnn`.
- Open: no Windows build, no antivirus/SmartScreen check, no code signing, no installer. The Windows machine of the owner (or Codex) must run the script once and report the bench lines and the DLL list.
