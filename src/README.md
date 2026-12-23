# Engine source map

The flat source directory follows the current CMake configuration. Files are grouped *conceptually* here without changing include paths.

## UCI and entry points

[main.cpp](main.cpp) · [uci.cpp](uci.cpp) · [uci.hpp](uci.hpp)

## Board and moves

[position.cpp](position.cpp) · [position.hpp](position.hpp) · [movegen.cpp](movegen.cpp) · [movegen.hpp](movegen.hpp) · [types.hpp](types.hpp)

## Search

[search.cpp](search.cpp) · [search.hpp](search.hpp) · [see.cpp](see.cpp) · [see.hpp](see.hpp) · [tt.cpp](tt.cpp) · [tt.hpp](tt.hpp)

## Evaluation

[eval.cpp](eval.cpp) · [eval.hpp](eval.hpp) · [evaluator.cpp](evaluator.cpp) · [evaluator.hpp](evaluator.hpp) · [nnue.cpp](nnue.cpp) · [nnue.hpp](nnue.hpp)

## Utilities and other binaries

[sha256.cpp](sha256.cpp) · [sha256.hpp](sha256.hpp) · [perft_main.cpp](perft_main.cpp) · [selfplay_main.cpp](selfplay_main.cpp)

The authoritative list of compiled sources and targets is [CMakeLists.txt](../CMakeLists.txt).
