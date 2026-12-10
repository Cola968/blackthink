// Native self-play search driver for NNUE data generation (docs/V0.5/STRENGTH-PLAN.md, amendment 2).
//
// It plays the part of a game that needs the engine: from a given opening (the random plies, chosen by the Python generator with
// Codex's RNG) it searches every ply with `nodes` (sampled plies) or `fast_nodes` (other plies), in-process, without UCI text or
// process start-up. It writes one JSON line per game; tools/nnue_datagen_native.py turns that into Codex' game record (FEN,
// position_id, result and termination come from python-chess there) and validates it with Codex' validate_game. A game that the
// validator rejects is replayed by the Python generator, so the native tool can never put an invalid record into a dataset.
//
// Input (stdin), one job per line:   <index> <opening move> <opening move> ...      ("-" = no opening moves)
// Output (stdout), one line per game: {"index":i,"engine":"...","moves":[...],"samples":[{"ply":..,"cp":..|null,"mate":..|null,"bestmove":".."}],
//                                     "over":"<native reason>","stats":{...}}
// The game-over rules mirror python-chess 2.0 `Board.is_game_over(claim_draw=True)` (checkmate, stalemate, insufficient material,
// 50-move and threefold-repetition claims); differences only cost a Python replay of that game.
#include <chrono>
#include <array>
#include <filesystem>
#include <fstream>
#include <limits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include "movegen.hpp"
#include "search.hpp"
#include "uci.hpp"

using namespace bt;

namespace {
bool has_ep_move(Position& p) {
  MoveList l;
  generate_legal(p, l);
  for (Move m : l)
    if (m.flags() == EP_CAPTURE) return true;
  return false;
}

// python-chess `_transposition_key`: pieces, side, clean castling rights, en passant square only if a legal en passant capture exists.
std::string tkey(Position& p) {
  std::string k;
  k.reserve(80);
  for (int sq = 0; sq < 64; ++sq) k.push_back(char('a' + p.piece_on(sq)));
  k.push_back(p.side == WHITE ? 'w' : 'b');
  k.push_back(char('0' + p.castling));
  k.push_back(';');
  if (p.ep != NO_SQ && has_ep_move(p)) k += std::to_string(p.ep);
  return k;
}

bool side_insufficient(const Position& p, Color c) {
  const U64 own = p.occupied(c), opp = p.occupied(~c);
  const U64 pawns = p.pieces(WHITE, PAWN) | p.pieces(BLACK, PAWN), knights = p.pieces(WHITE, KNIGHT) | p.pieces(BLACK, KNIGHT),
            bishops = p.pieces(WHITE, BISHOP) | p.pieces(BLACK, BISHOP), rooks = p.pieces(WHITE, ROOK) | p.pieces(BLACK, ROOK),
            queens = p.pieces(WHITE, QUEEN) | p.pieces(BLACK, QUEEN), kings = p.pieces(WHITE, KING) | p.pieces(BLACK, KING);
  if (own & (pawns | rooks | queens)) return false;
  if (own & knights) return __builtin_popcountll(own) <= 2 && !(opp & ~kings & ~queens);
  if (own & bishops) {
    constexpr U64 DARK = 0xAA55AA55AA55AA55ULL, LIGHT = ~DARK;
    const bool same = !(bishops & DARK) || !(bishops & LIGHT);
    return same && !pawns && !knights;
  }
  return true;
}

struct Game {
  Position pos;
  std::vector<Move> moves;
  std::vector<U64> hist;          // engine keys of the positions before `pos` (search repetition history)
  std::vector<std::string> keys;  // python-chess style keys of every position, incl. the current one
  std::vector<char> irreversible; // irreversible[j] = move j+1 (made in position j) is irreversible
  std::string reason;

  Game() { keys.push_back(tkey(pos)); }

  void play(Move m) {
    const bool pawn = type_of(pos.piece_on(m.from())) == PAWN;
    const bool zeroing = pawn || m.is_capture();
    const int castling_before = pos.castling;
    const bool ep_ceded = pos.ep != NO_SQ && has_ep_move(pos);
    hist.push_back(pos.key());
    Undo u;
    pos.make(m, u);
    moves.push_back(m);
    irreversible.push_back(zeroing || pos.castling != castling_before || ep_ceded);
    keys.push_back(tkey(pos));
  }

  bool over() {
    MoveList l;
    generate_legal(pos, l);
    if (l.n == 0) { reason = pos.in_check() ? "checkmate" : "stalemate"; return true; }
    if (side_insufficient(pos, WHITE) && side_insufficient(pos, BLACK)) { reason = "insufficient"; return true; }
    if (pos.halfmove >= 150) { reason = "75"; return true; }
    if (pos.halfmove >= 100) { reason = "50"; return true; }
    if (pos.halfmove >= 99) {
      for (Move m : l)
        if (!(type_of(pos.piece_on(m.from())) == PAWN || m.is_capture())) { reason = "50claim"; return true; }
    }
    // threefold: count the current position and the earlier ones back to the last irreversible move
    std::map<std::string, int> count;
    const int n = int(moves.size());
    count[keys[n]]++;
    for (int j = n - 1; j >= 0; --j) {
      if (irreversible[j]) break;  // move j+1 was irreversible: position j is not counted
      count[keys[j]]++;
    }
    if (count[keys[n]] >= 3) { reason = "threefold"; return true; }
    bool any2 = false;
    for (auto& kv : count) any2 = any2 || kv.second >= 2;
    if (any2) {
      for (Move m : l) {
        Undo u;
        pos.make(m, u);
        auto it = count.find(tkey(pos));
        const bool hit = it != count.end() && it->second >= 2;
        pos.unmake(m, u);
        if (hit) { reason = "threefold-next"; return true; }
      }
    }
    return false;
  }
};

// Experimental BTDATA1 pre-filtered spool. Raw game JSON remains the audit
// authority; global dedup, splits, manifests and D1-D6 are separate gates.
using PackedRow = std::array<std::uint8_t, 32>;
PackedRow pack_row(const Position& p, int cp, std::uint32_t game) {
  PackedRow r{};
  U64 occ = p.occupied();
  for (int i=0;i<8;++i) r[i] = std::uint8_t(occ >> (8*i));
  int k=0;
  while (occ) {
    int sq=__builtin_ctzll(occ);
    occ &= occ-1;
    const auto code=std::uint8_t(p.piece_on(sq));
    r[8+k/2] |= std::uint8_t(code << (4*(k%2)));
    ++k;
  }
  const auto score=std::uint16_t(std::int16_t(cp));
  r[24]=std::uint8_t(score); r[25]=std::uint8_t(score>>8);
  r[26]=255; r[27]=std::uint8_t(p.side);
  for(int i=0;i<4;++i) r[28+i]=std::uint8_t(game>>(8*i));
  return r;
}

std::string json_str(const std::string& s) { return "\"" + s + "\""; }
}  // namespace

int main(int argc, char** argv) {
  std::uint64_t nodes = 2000, fast_nodes = 0;
  std::string eval_file, packed_spool;
  int pack_max_cp = 1000;
  bool pack_include_unfinished = false;
  int hash_mb = 16, random_plies = 8, max_plies = 300, sample_every = 3;
  for (int i = 1; i < argc; ++i) {
    auto next = [&] { if (i + 1 >= argc) { std::fprintf(stderr, "missing value for %s\n", argv[i]); std::exit(2); } return argv[++i]; };
    if (!std::strcmp(argv[i], "--nodes")) nodes = std::strtoull(next(), nullptr, 10);
    else if (!std::strcmp(argv[i], "--fast-nodes")) fast_nodes = std::strtoull(next(), nullptr, 10);
    else if (!std::strcmp(argv[i], "--eval-file")) eval_file = next();
    else if (!std::strcmp(argv[i], "--packed-spool")) packed_spool = next();
    else if (!std::strcmp(argv[i], "--pack-max-cp")) pack_max_cp = std::atoi(next());
    else if (!std::strcmp(argv[i], "--pack-include-unfinished")) pack_include_unfinished = true;
    else if (!std::strcmp(argv[i], "--hash")) hash_mb = std::atoi(next());
    else if (!std::strcmp(argv[i], "--random-plies")) random_plies = std::atoi(next());
    else if (!std::strcmp(argv[i], "--max-plies")) max_plies = std::atoi(next());
    else if (!std::strcmp(argv[i], "--sample-every")) sample_every = std::atoi(next());
    else { std::fprintf(stderr, "unknown argument %s\n", argv[i]); return 2; }
  }
  std::shared_ptr<const nnue::Network> net;
  if (!eval_file.empty()) {
    std::string err;
    net = nnue::load_file(eval_file, err);
    if (!net) { std::fprintf(stderr, "teacher network rejected: %s\n", err.c_str()); return 2; }
  }
  std::ofstream spool;
  if (!packed_spool.empty()) {
    if (pack_max_cp<1 || pack_max_cp>32767 || std::filesystem::exists(packed_spool)) {
      std::fprintf(stderr,"packed spool needs a fresh path and valid score limit\n");
      return 2;
    }
    spool.open(packed_spool, std::ios::binary | std::ios::out);
    if (!spool) return 2;
  }
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream is(line);
    long long index;
    if (!(is >> index)) continue;
    if (spool.is_open() && (index<0 || index>std::numeric_limits<std::uint32_t>::max())) return 2;
    auto t0 = std::chrono::steady_clock::now();
    Game g;
    {
      std::string tok;
      while (is >> tok) {
        if (tok == "-") continue;
        Move m = parse_uci_move(g.pos, tok);
        if (m == Move()) { std::fprintf(stderr, "game %lld: illegal opening move %s\n", index, tok.c_str()); return 3; }
        g.play(m);
      }
    }
    Search search;  // a fresh search object per game (fresh TT, history, killers), like a fresh engine process
    if (net) search.ev_.set_network(net);
    search.tt.resize(std::size_t(hash_mb));
    search.clear();
    std::string samples;
    std::vector<PackedRow> packed_rows;
    std::uint64_t nodes_sampled = 0, nodes_fast = 0, n_sampled = 0, n_fast = 0;
    double sec_sampled = 0, sec_fast = 0;
    while (int(g.moves.size()) < max_plies && !g.over()) {
      const int ply = int(g.moves.size());
      if (ply < random_plies) { std::fprintf(stderr, "game %lld: opening shorter than random_plies\n", index); return 3; }
      const bool sampled = (ply - random_plies) % sample_every == 0;
      Limits lim;
      lim.nodes = (sampled || fast_nodes == 0) ? nodes : fast_nodes;
      auto s0 = std::chrono::steady_clock::now();
      search.stop = false;  // like Uci::cmd_go: a node-limited search leaves `stop` set
      search.pondering = false;
      SearchResult r = search.run(g.pos, g.hist, lim);
      double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - s0).count();
      if (r.best == Move()) { std::fprintf(stderr, "game %lld ply %d: no move\n", index, ply); return 3; }
      if (sampled) { nodes_sampled += r.nodes; sec_sampled += sec; ++n_sampled; } else { nodes_fast += r.nodes; sec_fast += sec; ++n_fast; }
      if (sampled) {
        std::string cp = "null", mate = "null";
        if (r.depth > 0) {
          if (r.score >= VALUE_MATE_BOUND) mate = std::to_string((VALUE_MATE - r.score + 1) / 2);
          else if (r.score <= -VALUE_MATE_BOUND) mate = "-" + std::to_string((VALUE_MATE + r.score) / 2);
          else cp = std::to_string(r.score);
        }
        if (spool.is_open() && r.depth>0 && std::abs(r.score)<=pack_max_cp &&
            std::abs(r.score)<VALUE_MATE_BOUND && !g.pos.in_check() &&
            !r.best.is_capture() && !r.best.is_promo())
          packed_rows.push_back(pack_row(g.pos,r.score,std::uint32_t(index)));
        if (!samples.empty()) samples += ",";
        samples += "{\"ply\":" + std::to_string(ply) + ",\"cp\":" + cp + ",\"mate\":" + mate + ",\"bestmove\":" + json_str(r.best.str()) + "}";
      }
      g.play(r.best);
    }
    // Finalize WDL only after the actual game outcome is known. Unknown
    // results stay 255 and are omitted by default, just like direct_pack.
    const bool finished=g.over();
    if (spool.is_open() && (finished || pack_include_unfinished)) {
      for (auto& row : packed_rows) {
        if (finished) {
          row[26] = g.reason=="checkmate"
            ? std::uint8_t(row[27]==std::uint8_t(g.pos.side) ? 0 : 2) : 1;
        }
        spool.write(reinterpret_cast<const char*>(row.data()),row.size());
      }
      if (!spool) return 4;
    }
    std::string mv;
    for (Move m : g.moves) mv += (mv.empty() ? "" : ",") + json_str(m.str());
    double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    char buf[512];
    std::snprintf(buf, sizeof buf,
                  "{\"nodes_sampled\":%llu,\"nodes_fast\":%llu,\"searches_sampled\":%llu,\"searches_fast\":%llu,\"seconds_sampled\":%.4f,\"seconds_fast\":%.4f,"
                  "\"game_seconds\":%.4f,\"nodes_are_real\":true}",
                  (unsigned long long)nodes_sampled, (unsigned long long)nodes_fast, (unsigned long long)n_sampled, (unsigned long long)n_fast,
                  sec_sampled, sec_fast, wall);
    std::printf("{\"index\":%lld,\"engine\":%s,\"moves\":[%s],\"samples\":[%s],\"over\":%s,\"stats\":%s}\n", index, json_str(ENGINE_NAME).c_str(),
                mv.c_str(), samples.c_str(), json_str(finished ? g.reason : "ply-limit").c_str(), buf);
    std::fflush(stdout);
  }
  if (spool.is_open()) { spool.flush(); if (!spool) return 4; }
  return 0;
}

