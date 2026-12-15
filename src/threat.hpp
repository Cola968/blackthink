#pragma once
#include "position.hpp"
#include <array>
#include <memory>
#include <string>
namespace bt::threat {
constexpr int PER_SIDE=16, INPUTS=2*PER_SIDE, HIDDEN=8, SCORE_CAP=96;
using Features=std::array<int,INPUTS>;
struct State {
  bool valid=false;
  U64 occupied=0;
  std::array<U64,12> pieces{}, attacks{};
  Features features{}; // white, black; reorder at inference for side to move
};
void refresh(const Position&, State&, const State* parent=nullptr);
Features oriented(const State&, Color);
int probe_score(const Features&); // fixed, untrained diagnostic; never a release recommendation
struct Model {
  std::array<std::uint8_t,32> base_checksum{};
  std::array<int,HIDDEN> bias{}, output{};
  std::array<std::array<int,INPUTS>,HIDDEN> weights{};
  int output_bias=0;
  int infer(const Features&) const;
};
std::shared_ptr<const Model> load(const std::string&, const std::array<std::uint8_t,32>&, std::string&);
std::string checksum_hex(const std::array<std::uint8_t,32>&);
}
