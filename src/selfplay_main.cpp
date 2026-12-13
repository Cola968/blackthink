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
// Optional --btd-dir writes quarantine BTDATA1 blocks instead (no game JSON or Python replay).
// The game-over rules mirror python-chess 2.0 `Board.is_game_over(claim_draw=True)` (checkmate, stalemate, insufficient material,
// 50-move and threefold-repetition claims); differences only cost a Python replay of that game.
#include <chrono>
#include <bit>
#include <algorithm>
#include <memory>
#include "soft_label_policy.hpp"
#include <limits>
#include "btdata_blocks.hpp"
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
// Cheap pre-search superset of the downstream geometry classifier.
// Target mode stores rows ONLY after the ordinary 40k-budget search.
bool targeted_candidate(const Position& p) {
  const int count=std::popcount(p.occupied());
  if (count<=12) return true;
  constexpr int values[]={100,320,330,500,900,0};
  int material=0,pressure=0;
  const int king=p.king_sq(p.side);
  for(int pt=0;pt<5;++pt) {
    auto ours=p.pieces(p.side,PieceType(pt)), theirs=p.pieces(~p.side,PieceType(pt));
    material+=values[pt]*(std::popcount(ours)-std::popcount(theirs));
    while(theirs) {
      int sq=std::countr_zero(theirs);theirs&=theirs-1;
      if(std::max(std::abs(sq%8-king%8),std::abs(sq/8-king/8))<=3)
        pressure+=pt==QUEEN?3:pt==ROOK?2:1;
    }
  }
  return material>=100 || pressure>=3;
}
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
  MoveList current_legal; // refreshed by over() before the search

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
    MoveList& l=current_legal; l.n=0;
    generate_legal(pos, l);
    if (l.n == 0) { reason = pos.in_check() ? "checkmate" : "stalemate"; return true; }
    if (side_insufficient(pos, WHITE) && side_insufficient(pos, BLACK)) { reason = "insufficient"; return true; }
    if (pos.halfmove >= 150) { reason = "75"; return true; }
    if (pos.halfmove >= 100) { reason = "50"; return true; }
    if (pos.halfmove >= 99) {
      for (Move m : l) {
        if (type_of(pos.piece_on(m.from())) == PAWN || m.is_capture()) continue;
        Undo u; pos.make(m, u);
        MoveList replies; generate_legal(pos, replies);
        pos.unmake(m, u);
        // A move ending the game (e.g. checkmate) cannot establish a fifty-move claim.
        if (replies.n) { reason = "50claim"; return true; }
      }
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

std::uint64_t mix64(std::uint64_t x) {
  x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
  x=(x^(x>>27))*0x94d049bb133111ebULL;
  return x^(x>>31);
}
std::string json_str(const std::string& s) { return "\"" + s + "\""; }
}  // namespace

int main(int argc, char** argv) try {
  std::uint64_t nodes = 2000, fast_nodes = 0;
  std::string eval_file, btd_dir, soft_profile;
  bool native_openings=false;unsigned deep_sample_percent=0;
  SearchParams teacher_params;
  std::uint64_t split_seed = 0, start_block = 0, block_games = 500;
  unsigned validation_percent = 10;
  int hash_mb = 16, random_plies = 8, max_plies = 300, sample_every = 3;
  for (int i = 1; i < argc; ++i) {
    auto next = [&] { if (i + 1 >= argc) { std::fprintf(stderr, "missing value for %s\n", argv[i]); std::exit(2); } return argv[++i]; };
    if (!std::strcmp(argv[i], "--nodes")) nodes = std::strtoull(next(), nullptr, 10);
    else if (!std::strcmp(argv[i], "--fast-nodes")) fast_nodes = std::strtoull(next(), nullptr, 10);
    else if (!std::strcmp(argv[i], "--experimental-soft-profile")) soft_profile=next();
    else if (!std::strcmp(argv[i], "--native-openings")) native_openings=true;
    else if (!std::strcmp(argv[i], "--deep-sample-percent")) deep_sample_percent=std::stoul(next());
    else if (!std::strcmp(argv[i], "--eval-file")) eval_file = next();
    else if (!std::strcmp(argv[i], "--btd-dir")) btd_dir = next();
    else if (!std::strcmp(argv[i], "--split-seed")) split_seed = std::stoull(next());
    else if (!std::strcmp(argv[i], "--start-block")) start_block = std::stoull(next());
    else if (!std::strcmp(argv[i], "--block-games")) block_games = std::stoull(next());
    else if (!std::strcmp(argv[i], "--validation-percent")) validation_percent = std::stoul(next());
    else if (!std::strcmp(argv[i], "--param")) {
      const std::string arg = next();
      const auto eq = arg.find('=');
      if (eq == std::string::npos) throw std::invalid_argument("expected --param Name=Value");
      const auto value = arg.substr(eq+1);
      std::size_t parsed = 0;
      const int n = std::stoi(value, &parsed);
      if (parsed != value.size() || !set_search_parameter(teacher_params, arg.substr(0, eq), n))
        throw std::invalid_argument("invalid teacher parameter: " + arg);
    }
    else if (!std::strcmp(argv[i], "--hash")) hash_mb = std::atoi(next());
    else if (!std::strcmp(argv[i], "--random-plies")) random_plies = std::atoi(next());
    else if (!std::strcmp(argv[i], "--max-plies")) max_plies = std::atoi(next());
    else if (!std::strcmp(argv[i], "--sample-every")) sample_every = std::atoi(next());
    else { std::fprintf(stderr, "unknown argument %s\n", argv[i]); return 2; }
  }
  if (!nodes || hash_mb <= 0 || sample_every <= 0 || random_plies < 0 || max_plies < random_plies)
    throw std::invalid_argument("invalid selfplay budget");
  if ((!soft_profile.empty()&&(soft_profile!="spike-narrow"&&soft_profile!="spike-predict"&&soft_profile!="spike-yield"&&soft_profile!="spike-rapid"&&soft_profile!="spike-forced"&&soft_profile!="spike-rapid-forced"&&soft_profile!="target40")) ||
      (!soft_profile.empty()&&(nodes!=40000||fast_nodes!=0||eval_file.empty())) ||
      deep_sample_percent>100 || (deep_sample_percent&&!soft_profile.size()))
    throw std::invalid_argument("invalid experimental soft profile; requires NNUE, --nodes 40000, no fast-nodes");
  const bool targeted=soft_profile=="target40";
  const bool skip_forced=soft_profile=="spike-forced"||soft_profile=="spike-rapid-forced";
  if(skip_forced&&(btd_dir.empty()||!native_openings))throw std::invalid_argument("forced skip requires native BTD output");
  if(targeted && (btd_dir.empty() || !native_openings || deep_sample_percent!=0))
    throw std::invalid_argument("target40 requires native BTD output and no random deep fraction");
  std::unique_ptr<data::Blocks> blocks;
  if (!btd_dir.empty()) blocks = std::make_unique<data::Blocks>(btd_dir, split_seed, validation_percent, start_block, block_games);
  std::shared_ptr<const nnue::Network> net;
  if (!eval_file.empty()) {
    std::string err;
    net = nnue::load_file(eval_file, err);
    if (!net) { std::fprintf(stderr, "teacher network rejected: %s\n", err.c_str()); return 2; }
  }
  std::string line;
  while (std::getline(std::cin, line)) {
    if (blocks && line == "commit") { blocks->commit(); continue; }
    std::istringstream is(line);
    long long index;
    if (!(is >> index)) { if (blocks) throw std::invalid_argument("invalid game index"); continue; }
    if (blocks && (index < 0 || std::uint64_t(index) > std::numeric_limits<std::uint32_t>::max()))
      throw std::invalid_argument("game index outside uint32");
    auto t0 = std::chrono::steady_clock::now();
    Game g;
    if (native_openings) {
      std::string extra;
      if (index<0||std::uint64_t(index)>0xffffffffULL||(is>>extra))
        throw std::invalid_argument("native opening jobs must contain only uint32 game ID");
      for(int ply=0;ply<random_plies&&!g.over();++ply){
        MoveList l;generate_legal(g.pos,l);
        std::sort(l.m,l.m+l.n,[](Move a,Move b){return a.v<b.v;});
        const auto h=mix64(split_seed^mix64(std::uint64_t(index))^mix64(std::uint64_t(ply)+0x9e3779b97f4a7c15ULL));
        g.play(l.m[h%l.n]);
      }
    } else {
      std::string tok;
      while (is >> tok) {
        if (tok == "-") continue;
        if (blocks && g.over()) throw std::invalid_argument("opening continues after terminal position");
        Move m = parse_uci_move(g.pos, tok);
        if (m == Move()) { std::fprintf(stderr, "game %lld: illegal opening move %s\n", index, tok.c_str()); return 3; }
        g.play(m);
      }
    }
    if (blocks && (int(g.moves.size()) > random_plies ||
                   (int(g.moves.size()) < random_plies && !g.over())))
      throw std::invalid_argument("opening length does not match random_plies");
    auto search_owner=std::make_unique<Search>(std::size_t(hash_mb));
    Search& search=*search_owner;  // fresh, zero-initialized TT and heuristics, once per game
    search.params = teacher_params;
    search.apply_params();
    if (net) search.ev_.set_network(net);
    std::string samples;
    std::vector<data::Record> rows;
    std::uint64_t nodes_sampled = 0, nodes_fast = 0, n_sampled = 0, n_fast = 0;
    double sec_sampled = 0, sec_fast = 0;
    std::uint64_t target_deep_searches=0,forced_skips=0;
    while (int(g.moves.size()) < max_plies && !g.over()) {
      const int ply = int(g.moves.size());
      if (ply < random_plies) { std::fprintf(stderr, "game %lld: opening shorter than random_plies\n", index); return 3; }
      const bool sampled = (ply - random_plies) % sample_every == 0;
      Limits lim;
      lim.nodes = (sampled || fast_nodes == 0) ? nodes : fast_nodes;
      auto s0 = std::chrono::steady_clock::now();
      search.stop = false;  // like Uci::cmd_go: a node-limited search leaves `stop` set
      search.pondering = false;
      const bool deep=sampled&&deep_sample_percent&&
        mix64(split_seed^mix64(std::uint64_t(index))^mix64(std::uint64_t(ply)+0x31a0b7ULL))%100<deep_sample_percent;
      const bool target_deep=targeted&&sampled&&!g.pos.in_check()&&targeted_candidate(g.pos);
      target_deep_searches+=target_deep;
      SearchResult r;
      // A single legal check evasion/capture/promotion cannot enter BTD and
      // cannot be improved by spending search nodes. Explicitly omit score.
      // Following search history may differ; only in a new experimental campaign.
      if(skip_forced&&g.current_legal.n==1&&(g.pos.in_check()||g.current_legal.m[0].is_capture()||g.current_legal.m[0].is_promo())){
        r.best=g.current_legal.m[0];++forced_skips;
      }else if(soft_profile.empty()||deep||target_deep)r=search.run(g.pos,g.hist,lim);
      else r=soft_pilot::search_position(search,g.pos,g.hist,targeted||soft_profile=="spike-forced"?"spike-narrow":soft_profile=="spike-rapid-forced"?"spike-rapid":soft_profile).result;
      double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - s0).count();
      if (r.best == Move()) { std::fprintf(stderr, "game %lld ply %d: no move\n", index, ply); return 3; }
      if (sampled) { nodes_sampled += r.nodes; sec_sampled += sec; ++n_sampled; } else { nodes_fast += r.nodes; sec_fast += sec; ++n_fast; }
      if (sampled && blocks) {
        if ((!targeted||target_deep) && r.depth > 0 && r.score >= -1000 && r.score <= 1000 && !g.pos.in_check() && !r.best.is_capture() && !r.best.is_promo())
          rows.push_back(data::pack(g.pos, r.score, std::uint32_t(index)));
      } else if (sampled) {
        std::string cp = "null", mate = "null";
        if (r.depth > 0) {
          if (r.score >= VALUE_MATE_BOUND) mate = std::to_string((VALUE_MATE - r.score + 1) / 2);
          else if (r.score <= -VALUE_MATE_BOUND) mate = "-" + std::to_string((VALUE_MATE + r.score) / 2);
          else cp = std::to_string(r.score);
        }
        if (!samples.empty()) samples += ",";
        samples += "{\"ply\":" + std::to_string(ply) + ",\"cp\":" + cp + ",\"mate\":" + mate + ",\"bestmove\":" + json_str(r.best.str()) + "}";
      }
      g.play(r.best);
    }
    if (blocks) {
      const bool finished = g.over();
      const int winner = !finished ? -2 : g.reason == "checkmate" ? int(~g.pos.side) : -1;
      blocks->add(std::uint32_t(index), winner, rows, finished ? g.reason : "ply-limit");
      if (native_openings) {
        std::string trajectory;
        for (Move m : g.moves) trajectory+=(trajectory.empty()?"":",")+json_str(m.str());
        if(targeted)
          std::printf("{\"index\":%lld,\"rows\":%zu,\"winner\":%d,\"nodes\":%llu,\"searches\":%llu,\"reason\":%s,\"moves\":[%s],\"target_deep_searches\":%llu,\"target_deep_rows\":%zu}\n",
                      index,rows.size(),winner,(unsigned long long)(nodes_sampled+nodes_fast),
                      (unsigned long long)(n_sampled+n_fast),json_str(finished?g.reason:"ply-limit").c_str(),trajectory.c_str(),
                      (unsigned long long)target_deep_searches,rows.size());
        else if(skip_forced)
          std::printf("{\"index\":%lld,\"rows\":%zu,\"winner\":%d,\"nodes\":%llu,\"searches\":%llu,\"reason\":%s,\"moves\":[%s],\"forced_skips\":%llu}\n",
                    index,rows.size(),winner,(unsigned long long)(nodes_sampled+nodes_fast),
                    (unsigned long long)(n_sampled+n_fast-forced_skips),json_str(finished?g.reason:"ply-limit").c_str(),trajectory.c_str(),(unsigned long long)forced_skips);
        else
          std::printf("{\"index\":%lld,\"rows\":%zu,\"winner\":%d,\"nodes\":%llu,\"searches\":%llu,\"reason\":%s,\"moves\":[%s]}\n",
                    index,rows.size(),winner,(unsigned long long)(nodes_sampled+nodes_fast),
                    (unsigned long long)(n_sampled+n_fast),json_str(finished?g.reason:"ply-limit").c_str(),trajectory.c_str());
      } else {
        std::printf("{\"index\":%lld,\"rows\":%zu,\"winner\":%d}\n",index,rows.size(),winner);
      }
      std::fflush(stdout);
      continue;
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
                mv.c_str(), samples.c_str(), json_str(g.over() ? g.reason : "ply-limit").c_str(), buf);
    std::fflush(stdout);
  }
  if (blocks) blocks->commit();
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr, "native selfplay: %s\n", e.what());
  return 3;
}


