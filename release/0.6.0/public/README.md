# Blackthink

Blackthink is a free UCI chess engine for Windows (x64). It is closed source; this repository contains only the compiled releases. Current version: 0.6.0.

It is a hobby project. I wanted to see how far an engine with an NNUE evaluation can get when everything, including the network training data, comes from the engine's own games. Search is a fairly ordinary alpha-beta search; the evaluation is a single hidden layer of 512 units trained in generations, each generation learning from games played with the previous network.

I have not submitted it to any rating list yet, so there is no official Elo. My own match results against a few other engines are only useful for comparing versions of Blackthink with each other.

## Download and use

Take `Blackthink-0.6.0-Windows-x64.zip` from the Releases page, unpack the whole archive, and add `blackthink.exe` to a UCI GUI. `blackthink.bnn` must stay in the same folder as the exe; the engine looks for it there, not in the working directory. If it is missing you get a warning and a much weaker classical evaluation. `SHA256SUMS.txt` has the checksums.

Defaults are Hash 16 MB, Threads 1, Move Overhead 30 ms, no pondering. The many other options are test switches for development and should stay at their defaults.

## Notes

- UCI only. No opening book, no tablebases, no learning.
- Needs a 64-bit x86 CPU. The network evaluation uses AVX2 when the CPU has it and a slower scalar path otherwise. I have only tested on one Ryzen 7 5700X with Windows 11, so other hardware may show problems; please open an issue if it does.
- See `KNOWN-LIMITATIONS.md`.

## Licence

Free to use and to redistribute unmodified, not open source. See `LICENSE.txt`.

## Acknowledgements

Thanks to the people who run chess engine rating lists and to the chess programming community for the public documentation of the techniques used here. Blackthink was developed with substantial help from AI coding assistants (Claude and Codex, and ChatGPT for review); I directed the work and decided what to keep.
