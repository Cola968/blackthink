// Separate experiment (owner's approval 2026-12-30): reads the published "binpack" format from its public description and writes our 32-byte records.
// Own code, written from the format description only. The results never enter the candidate's data.
// usage: leela_conv <file> check <chains>            replay chains, legality and score statistics, no output file
//        leela_conv <file> convert <exclude.hex> <out prefix> <million positions> <first block> <block step>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <unordered_set>
#include <vector>
#include "attacks.hpp"
#include "movegen.hpp"
#include "position.hpp"
using namespace bt;
#pragma pack(push, 1)
struct Rec { U64 occ; std::uint8_t nib[16]; std::int16_t score; std::uint8_t wdl, stm; std::uint32_t game; };
#pragma pack(pop)
static_assert(sizeof(Rec) == 32);
constexpr int NONE = 32002;  // marks positions that the publishers filtered out
static Rec pack(const Position& p, int score, int wdl, std::uint32_t game) {
  Rec r{};
  r.occ = p.occupied(); r.score = std::int16_t(score); r.stm = std::uint8_t(p.side); r.wdl = std::uint8_t(wdl); r.game = game;
  int k = 0;
  for (U64 b = r.occ; b; b &= b - 1, ++k) r.nib[k / 2] |= std::uint8_t(p.piece_on(__builtin_ctzll(b)) << (4 * (k % 2)));
  return r;
}
static int be16(const std::uint8_t* d) { return d[0] << 8 | d[1]; }
static std::int16_t unfold(std::uint16_t r) {  // sign was stored in bit 0, the value bits of negative numbers were flipped
  r = std::uint16_t(r >> 1 | r << 15);
  if (r & 0x8000) r ^= 0x7FFF;
  return std::int16_t(r);
}
struct Bits {
  const std::uint8_t* d; std::size_t n, at = 0; bool bad = false;
  int get(int k) { int v = 0; while (k--) { if (at / 8 >= n) { bad = true; return 0; } v = v << 1 | (d[at / 8] >> (7 - at % 8) & 1); ++at; } return v; }
  int index(int count) { int k = 0; while ((1 << k) < count) ++k; return get(k); }  // enough bits for 0 .. count-1
  int var() { int v = 0, s = 0; for (;;) { const int b = get(5); v |= (b & 15) << s; if (!(b & 16) || bad || s > 12) return v; s += 4; } }
};
static int nth(U64 b, int i) { while (i-- && b) b &= b - 1; return b ? __builtin_ctzll(b) : -1; }
static std::string fen_of(const std::uint8_t* d, int rule50, int ply) {
  U64 occ = 0; for (int i = 0; i < 8; ++i) occ = occ << 8 | d[i];
  char b[64]; std::memset(b, 0, 64); bool black = false; int ep = -1; std::string cr; int k = 0, wk = 0, bk = 0;
  std::vector<int> rooks;
  for (U64 o = occ; o; o &= o - 1, ++k) {
    if (k >= 32) return "";
    const int q = __builtin_ctzll(o), v = d[8 + k / 2] >> (4 * (k % 2)) & 15;
    if (v < 12) b[q] = "PpNnBbRrQqKk"[v];
    else if (v == 12) { b[q] = q / 8 == 3 ? 'P' : 'p'; ep = q / 8 == 3 ? q - 8 : q + 8; }
    else if (v == 13) { b[q] = 'R'; rooks.push_back(q); }
    else if (v == 14) { b[q] = 'r'; rooks.push_back(q); }
    else { b[q] = 'k'; black = true; }
    if (b[q] == 'K') wk = q;
    if (b[q] == 'k') bk = q;
  }
  for (const char c : {'K', 'Q', 'k', 'q'}) for (int q : rooks) if (q == (c == 'K' ? 7 : c == 'Q' ? 0 : c == 'k' ? 63 : 56) && (c < 'a' ? wk == 4 : bk == 60)) cr += c;
  std::string f;
  for (int r = 7; r >= 0; --r) {
    int e = 0;
    for (int c = 0; c < 8; ++c) { const char y = b[r * 8 + c]; if (!y) { ++e; continue; } if (e) f += char('0' + e); e = 0; f += y; }
    if (e) f += char('0' + e);
    if (r) f += '/';
  }
  return f + (black ? " b " : " w ") + (cr.empty() ? "-" : cr) + " " + (ep < 0 ? "-" : sq_name(ep)) + " " + std::to_string(rule50) + " " + std::to_string(ply / 2 + 1);
}
static Move find(Position& p, int from, int to, int promo) {  // promo: piece type or 0
  MoveList l; generate_legal(p, l);
  for (Move m : l) if (m.from() == from && m.to() == to && (m.is_promo() ? int(m.promo_type()) : 0) == promo) return m;
  return Move();
}
static Move read_move(Position& p, Bits& b) {
  const Color us = p.side; const U64 own = p.occupied(us), opp = p.occupied(~us), occ = own | opp;
  const int from = nth(own, b.index(__builtin_popcountll(own)));
  if (from < 0) return Move();
  const PieceType t = type_of(p.piece_on(from));
  if (t == PAWN) {
    const int up = us == WHITE ? 8 : -8, r = from / 8;
    U64 to = att::T.pawn[us][from] & (opp | (p.ep == NO_SQ ? 0 : 1ULL << p.ep));
    if (!(occ >> (from + up) & 1)) { to |= 1ULL << (from + up); if (r == (us == WHITE ? 1 : 6) && !(occ >> (from + 2 * up) & 1)) to |= 1ULL << (from + 2 * up); }
    const int n = __builtin_popcountll(to);
    if (r == (us == WHITE ? 6 : 1)) { const int i = b.index(4 * n); return find(p, from, nth(to, i / 4), KNIGHT + i % 4); }
    return find(p, from, nth(to, b.index(n)), 0);
  }
  if (t == KING) {
    const U64 to = att::T.king[from] & ~own; const int n = __builtin_popcountll(to), wk = us == WHITE ? 1 : 4, wq = us == WHITE ? 2 : 8;
    const int rights = !!(p.castling & wk) + !!(p.castling & wq), i = b.index(n + rights);
    if (i < n) return find(p, from, nth(to, i), 0);
    return find(p, from, from + ((p.castling & wq) && i == n ? -2 : 2), 0);
  }
  const U64 to = (t == KNIGHT ? att::T.knight[from] : t == BISHOP ? att::bishop(from, occ) : t == ROOK ? att::rook(from, occ) : att::bishop(from, occ) | att::rook(from, occ)) & ~own;
  return find(p, from, nth(to, b.index(__builtin_popcountll(to))), 0);
}
int main(int argc, char** argv) {
  if (argc < 4) return 2;
  const bool check = !std::strcmp(argv[2], "check"); if (!check && argc < 8) return 2;
  std::unordered_set<std::string> ex; std::FILE* out[2] = {nullptr, nullptr};
  if (!check) {
    std::ifstream f(argv[3]); std::string l;
    while (std::getline(f, l)) {
      while (!l.empty() && l.back() == '\r') l.pop_back();
      if (l.size() != 50) { std::puts("bad exclusion line"); return 1; }
      std::string k(25, '\0'); for (int i = 0; i < 25; ++i) k[std::size_t(i)] = char(std::stoi(l.substr(std::size_t(i) * 2, 2), nullptr, 16));
      ex.insert(k);
    }
    if (ex.empty()) return 1;
    for (int v = 0; v < 2; ++v) if (!(out[v] = std::fopen((std::string(argv[4]) + (v ? "-val.btd" : "-train.btd")).c_str(), "wb"))) return 1;
  }
  const std::uint64_t goal = check ? std::strtoull(argv[3], nullptr, 10) : std::uint64_t(std::atof(argv[5]) * 1e6);
  const long first = check ? 0 : std::atol(argv[6]), step = check ? 1 : std::atol(argv[7]);
  std::uint64_t men[4] = {}, hist[8] = {}, res_by[21][3] = {}, dups = 0, looked = 0; std::vector<std::uint64_t> bloom(check ? 1 << 24 : 0); 
  std::ifstream f(argv[1], std::ios::binary); std::vector<std::uint8_t> c;
  std::uint64_t chains = 0, bad = 0, seen = 0, none = 0, incheck = 0, tact = 0, big = 0, blocked = 0, written = 0, wdl[3] = {0, 0, 0}, cont = 0, jump[2] = {0, 0}; double dmat = 0; std::uint64_t nmat = 0;
  for (long blk = 0; f && (check ? chains < goal : written < goal); ++blk) {
    char h[8]; if (!f.read(h, 8)) break;
    if (std::memcmp(h, "BINP", 4)) { std::printf("block %ld: wrong magic\n", blk); return 1; }
    std::uint32_t n; std::memcpy(&n, h + 4, 4); if (n > 200u << 20) { std::puts("block too large"); return 1; }
    if (blk % step != first % step) { f.seekg(n, std::ios::cur); continue; }
    c.resize(n); if (!f.read(reinterpret_cast<char*>(c.data()), n)) break;
    for (std::size_t i = 0; i + 34 <= n && (check ? chains < goal : written < goal);) {
      const std::uint8_t* s = c.data() + i; const int mv = be16(s + 24), pr = be16(s + 28), plies = be16(s + 32);
      int score = unfold(std::uint16_t(be16(s + 26))), ply = pr & 0x3FFF, res = unfold(std::uint16_t(pr >> 14)); i += 34; ++chains;
      Position p; const std::string fen = fen_of(s, be16(s + 30), ply); Bits b{c.data() + i, n - i};
      const int type = mv >> 14, from = mv >> 8 & 63, to0 = mv >> 2 & 63; int to = to0;
      bool ok = !fen.empty() && p.set_fen(fen);
      if (ok && type == 2) to = from + (to0 > from ? 2 : -2);   // castling is stored as king takes rook
      Move m = ok ? find(p, from, to, type == 1 ? KNIGHT + (mv & 3) : 0) : Move();
      const std::uint32_t game = std::uint32_t(chains * 2654435761u);
      for (int k = 0;; ++k) {
        if (m == Move()) { ++bad; if (bad <= 5) std::printf("illegal: chain %llu ply %d of %d: %s\n", (unsigned long long)chains, k, plies, p.fen().c_str()); ok = false; break; }
        ++seen;
        if (score == NONE) ++none;
        else if (p.in_check()) ++incheck;
        else if (m.is_capture() || m.is_promo()) ++tact;
        else if (std::abs(score) >= 10000) ++big;
        else {
          ++wdl[res + 1];
          const Rec r = pack(p, score, res + 1, game);
          if (check) {
            ++men[std::min((__builtin_popcountll(r.occ) - 1) / 8, 3)];
            static const int E[7] = {25, 100, 200, 400, 1000, 2000, 4000}; int e = 0; while (e < 7 && std::abs(score) >= E[e]) ++e; ++hist[e];
            ++res_by[std::clamp((score + 1050) / 100, 0, 20)][res + 1];
            const std::uint64_t hk = p.key() * 0x9E3779B97F4A7C15ULL, bit = 1ULL << (hk & 63); std::uint64_t& w = bloom[hk >> 40]; ++looked; dups += (w & bit) != 0; w |= bit;
            static const int V[6] = {1, 3, 3, 5, 9, 0}; int d = 0; for (int q = 0; q < 12; ++q) d += (color_of(q) == p.side ? 1 : -1) * V[q % 6] * __builtin_popcountll(p.pieces(color_of(q), type_of(q)));
            if (std::abs(d) >= 3) { dmat += (d > 0) == (score > 0); ++nmat; }
          } else {
            std::string key(reinterpret_cast<const char*>(&r), 24); key.push_back(char(r.stm));
            if (ex.count(key)) ++blocked; else { std::fwrite(&r, 32, 1, out[game % 200 == 0]); ++written; }
          }
        }
        if (k == plies) break;
        Undo u; p.make(m, u); m = read_move(p, b);
        const int d = unfold(std::uint16_t(b.var())), prev = score; score = std::int16_t(-prev + d); res = -res;
        if (b.bad) { ++bad; ok = false; break; }
        if (std::abs(prev) < 300 && std::abs(score) < 10000) { ++cont; jump[0] += std::uint64_t(std::abs(score + prev)); jump[1] += std::uint64_t(std::abs(score - prev)); }
      }
      if (!ok) break;   // the position in the block is lost: go on with the next block
      i += (b.at + 7) / 8;
    }
  }
  for (auto* o : out) if (o) std::fclose(o);
  std::printf("chains %llu, broken %llu, positions %llu: filtered by the publisher %llu, in check %llu, tactical %llu, |score| >= 10000 %llu, excluded %llu, written %llu\n", (unsigned long long)chains, (unsigned long long)bad,
              (unsigned long long)seen, (unsigned long long)none, (unsigned long long)incheck, (unsigned long long)tact, (unsigned long long)big, (unsigned long long)blocked, (unsigned long long)written);
  std::printf("L/D/W for the side to move %llu/%llu/%llu; mean |score + previous| %.1f, |score - previous| %.1f; material sign agrees %.1f %% of %llu\n", (unsigned long long)wdl[0], (unsigned long long)wdl[1], (unsigned long long)wdl[2],
              cont ? double(jump[0]) / double(cont) : 0, cont ? double(jump[1]) / double(cont) : 0, nmat ? 100 * dmat / double(nmat) : 0, (unsigned long long)nmat);
  if (check && looked) {
    std::printf("men 1-8/9-16/17-24/25-32: %.1f/%.1f/%.1f/%.1f %%; repeated positions about %.2f %%\n|score| <25/<100/<200/<400/<1000/<2000/<4000/more:", 100. * double(men[0]) / double(looked), 100. * double(men[1]) / double(looked), 100. * double(men[2]) / double(looked), 100. * double(men[3]) / double(looked), 100. * double(dups) / double(looked));
    for (auto h : hist) std::printf(" %.1f", 100. * double(h) / double(looked));
    std::puts(" %\nscore: average result for the side to move (share of draws)");
    for (int i = 0; i < 21; ++i) if (const double n = double(res_by[i][0] + res_by[i][1] + res_by[i][2]); n > 0) std::printf("%+5d: %.3f (%.2f) n %.0f\n", (i - 10) * 100, (double(res_by[i][2]) + .5 * double(res_by[i][1])) / n, double(res_by[i][1]) / n, n);
  }
  return bad ? 1 : 0;
}
