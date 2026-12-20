# Blackthink

Blackthink is a UCI chess engine written in C++20. I started it in December 2026 to see how strong an engine I could train on its own games using my home PC.

Most of my experiments involve changing the search or training a new network. I train the networks on an RTX 4070 and run matches on a Ryzen 7 5700X. You can also find [Blackthink on Lichess](https://lichess.org/@/Blackthink).

## Download

I'm preparing the first public Windows x64 build. Once it's ready, you'll find it under [Releases](https://github.com/Cola968/blackthink-releases/releases).

To play against Blackthink, extract the archive and add `blackthink.exe` to a UCI chess GUI such as Cute Chess, Arena or BanksiaGUI. You don't need a GPU.

Keep `blackthink.bnn` next to the executable. Blackthink loads it automatically. If the file is missing or damaged, the engine will still play, but it will switch to a much weaker classical evaluation. If you're running a tournament, check the engine log before starting the first game.

## Strength

I ran a 600-game gauntlet with the 0.6.0 release candidate at 10 seconds per game plus 0.1 seconds per move, using one thread. The results are from Blackthink's point of view.

| Opponent | Wins | Draws | Losses | Score |
| --- | ---: | ---: | ---: | ---: |
| Stash 33 | 35 | 50 | 15 | 60.0% |
| Zangdar 2.30 | 45 | 39 | 16 | 64.5% |
| Drofa 4.1.0 | 37 | 38 | 25 | 56.0% |
| Cadie 2.1 | 34 | 31 | 35 | 49.5% |
| Black Marlin 5 | 30 | 49 | 21 | 54.5% |
| Princhess 0.19.0 | 33 | 49 | 18 | 57.5% |
| **Total** | **214** | **256** | **130** | **57.0%** |

Blackthink doesn't have an independent rating yet. If you run a match, I'd be particularly interested in games at longer time controls. Please include the time control, hardware and engine version when sharing results.

## About the engine

Blackthink uses an alpha-beta search with iterative deepening, principal variation search, null move pruning, late move reductions and singular extensions.

The NNUE network in 0.6.0 has 512 hidden neurons, eight king buckets and SCReLU activation. It's the thirteenth generation of the network. For this generation alone, an earlier version of Blackthink played 200,000 games against itself, producing roughly 13 million training positions before filtering.

I test changes both at fixed node counts and on the clock. That distinction matters when a change helps the engine find better moves but takes more time per position.

## Acknowledgements

Thanks to the contributors to the [Chess Programming Wiki](https://www.chessprogramming.org/) and everyone sharing their experiments on [TalkChess](https://talkchess.com/).

I also used [Stockfish](https://github.com/official-stockfish/Stockfish) and [python-chess](https://github.com/niklasf/python-chess) during development. AI coding assistants helped me write, debug and optimize the engine.

## License

I plan to distribute Blackthink free of charge as a closed-source engine. The release will include the license and third-party notices.

Independent testing, tournament games and published results are welcome.

Blackthink Team
