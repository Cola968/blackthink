#pragma once
#include "position.hpp"
#include <vector>
namespace bt {
// Root-only, opt-in. No calls from self-play or the search tree.
bool syzygy_files_ok(const std::string& path, std::string& reason);
bool syzygy_configure(const std::string& path);
Move syzygy_root(Position pos, const std::vector<U64>& history,
                 const std::string& path, int& score, bool rule50 = true);
}
