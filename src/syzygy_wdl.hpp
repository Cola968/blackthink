#pragma once
#include "position.hpp"
#include <string>

namespace bt::syzygy {
// Synthetic outcome scores, not centipawn or mate distances. Never cache them
// directly as ordinary TT scores across rule50/history contexts.
constexpr int WIN_SCORE = 20000;
enum class Wdl { Unknown, Loss, Draw, Win };
// Process-global Fathom path. Call only while all searches are stopped.
// Empty path disables probing; no downloads or network calls.
unsigned configure(const std::string& path);
#ifdef BT_USE_FATHOM
unsigned largest();
#else
inline constexpr unsigned largest() { return 0; }
#endif
Wdl probe(const Position& p);
}
