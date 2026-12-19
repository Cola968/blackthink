# Installation — Blackthink 0.6.0 (staging)

1. Unpack all files into **one** folder, e.g. `C:\Engines\Blackthink\`. Keep `blackthink.exe` and `blackthink.bnn` together; the network is looked up in the folder of the executable.
2. Verify the files: in PowerShell `Get-FileHash -Algorithm SHA256 .\blackthink.exe, .\blackthink.bnn` and compare with `SHA256SUMS.txt`.
3. In your UCI GUI/tournament manager add the engine, command = `blackthink.exe`, protocol UCI, working directory = any folder (the engine does not depend on it).
4. Recommended settings for rating-list style testing: `Threads=1`, `Hash=128/256/512`, `Ponder=false`, `OwnBook=false`, all other options at their defaults.
5. Quick check from a console: `echo uci | blackthink.exe` prints the option list and `uciok`; `echo isready` must print `readyok` **without** an `info string WARNING` line (a warning means the network was not found/loaded).

## Requirements
* Windows, 64-bit, x86-64 CPU. AVX2 recommended (see README).
* No Visual C++ redistributable, no additional DLLs are bundled or needed by design: the executable is statically linked against the C++ runtime and imports only `KERNEL32.dll` and the Windows Universal C Runtime API sets (`api-ms-win-crt-*`, part of Windows 10/11; older Windows may need the "Universal C Runtime" update). **Not yet verified on a clean machine.**
* Disk: ~8 MB (exe 1.75 MB + net 6.3 MB). Memory: Hash size plus a small working set (not measured; the 64 MiB stack reserve per thread is virtual address space).
* The engine writes no files and needs no write access to its folder.
