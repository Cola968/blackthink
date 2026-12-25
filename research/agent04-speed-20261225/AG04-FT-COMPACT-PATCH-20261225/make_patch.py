from pathlib import Path
import difflib,hashlib
base=Path('../../current-wide-v3/src')
out=Path('patched'); out.mkdir(exist_ok=True)
pins={'nnue.cpp':'1ba93b87a1f1d2bc3d47acccc1212a8a0fa30df1905976137c573a8f8715f10d'}
def replace(text,a,b,n=1):
 assert text.count(a)==n,(a,text.count(a),n)
 return text.replace(a,b)
h=(base/'nnue.hpp').read_text(); c=(base/'nnue.cpp').read_text()
assert hashlib.sha256(c.encode()).hexdigest()==pins['nnue.cpp']
h=replace(h,'namespace bt {','#ifndef BT_FT_COMPACT_ROWS\n#define BT_FT_COMPACT_ROWS 0\n#endif\n\nnamespace bt {')
h=replace(h,'  std::array<std::uint8_t, 32> checksum{};    // checksum stored in (and verified against) the file','''  std::array<std::uint8_t, 32> checksum{};    // checksum stored in (and verified against) the file
#if BT_FT_COMPACT_ROWS
  // Canonical feature count stays on disk; l0w uses packed row IDs only when this map is present.
  std::vector<std::uint16_t> ft_remap;
  int ft_stored_rows = 0;
#endif''')
h=replace(h,'std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error);','''std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error
#if BT_FT_COMPACT_ROWS
                                          , bool compact = false
#endif
                                          );''')
h=replace(h,'// Serialises a network (used by tests and by the C++ side of the format cross-check).','''// Serialises a full network (used by tests and by the C++ side of the format cross-check).
// Compact inference-only instances cannot reproduce discarded original bytes and throw logic_error.''')
c=replace(c,'#include <new>','#include <new>\n#if BT_FT_COMPACT_ROWS\n#include <stdexcept>\n#endif')
c=replace(c,'std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error) {','''#if BT_FT_COMPACT_ROWS
namespace {
constexpr std::uint16_t FT_INVALID = 0xffff;
bool keep_ft_row(int f, bool mirrored) {
  const int b = f / NUM_FEATURES, local = f % NUM_FEATURES;
  const int rel = local / 384, pt = (local % 384) / 64, sq = local % 64;
  if (pt != KING) return true; // Includes rank 1/8 pawns accepted by Position::set_fen.
  bool own_in = false, enemy_far = false;
  const int width = mirrored ? 2 : 4;
  for (int r = (b / 2) * 2; r < (b / 2) * 2 + 2; ++r)
    for (int file = (b % 2) * width; file < (b % 2 + 1) * width; ++file) {
      own_in |= r * 8 + file == sq;
      enemy_far |= std::max(std::abs(r - sq / 8), std::abs(file - sq % 8)) > 1;
    }
  return rel ? enemy_far : own_in;
}
void compact_ft(Network& net) {
  if (!net.king_buckets()) return; // A1 untouched.
  const int NF = net.num_features, H = net.hidden;
  std::vector<std::uint16_t> remap(NF, FT_INVALID);
  int count = 0;
  for (int f = 0; f < NF; ++f)
    if (keep_ft_row(f, net.mirrored)) remap[f] = std::uint16_t(count++);
  if (count != (net.mirrored ? 5632 : 5696))
    throw std::logic_error("BTNN: unexpected compact FT geometry");
  auto packed = aligned_array<std::int16_t>(std::size_t(count) * H);
  for (int f = 0; f < NF; ++f) if (remap[f] != FT_INVALID)
    std::memcpy(packed.get() + std::size_t(remap[f]) * H,
                net.l0w.get() + std::size_t(f) * H, std::size_t(H) * sizeof(std::int16_t));
  net.l0w = std::move(packed);
  net.ft_remap = std::move(remap);
  net.ft_stored_rows = count;
}
inline const std::int16_t* feature_row(const Network& net, int raw) {
  if (raw < 0 || raw >= net.num_features)
    throw std::logic_error("BTNN: feature id outside canonical range");
  const int row = net.ft_remap.empty() ? raw : net.ft_remap[raw];
  if (row == FT_INVALID)
    throw std::logic_error("BTNN: unreachable feature in compact FT");
  return net.l0w.get() + std::size_t(row) * net.hidden;
}
}  // namespace
#endif

std::shared_ptr<const Network> load_memory(const std::uint8_t* data, std::size_t size, std::string& error
#if BT_FT_COMPACT_ROWS
                                          , bool compact
#endif
                                          ) {''')
c=replace(c,'  return net;\n}', '''#if BT_FT_COMPACT_ROWS
  // Compact only AFTER validating every canonical original row, including discarded rows.
  if (compact) compact_ft(*net);
#endif
  return net;
}''')
c=replace(c,'  return load_memory(buf.data(), buf.size(), error);','''#if BT_FT_COMPACT_ROWS
  return load_memory(buf.data(), buf.size(), error, true);
#else
  return load_memory(buf.data(), buf.size(), error);
#endif''')
c=replace(c,'std::vector<std::uint8_t> serialise(const Network& net) {','''std::vector<std::uint8_t> serialise(const Network& net) {
#if BT_FT_COMPACT_ROWS
  // Never synthesize missing bytes or read past the packed buffer. Keep canonical BNN on disk.
  if (!net.ft_remap.empty())
    throw std::logic_error("BTNN: compact inference-only network cannot be serialized");
#endif''')
# Four separate feature-list loops look up once per raw ID before row's scalar/SIMD loop.
c=replace(c,'    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;', '''#if BT_FT_COMPACT_ROWS
    const std::int16_t* w = feature_row(net, features[k]);
#else
    const std::int16_t* w = net.l0w.get() + std::size_t(features[k]) * H;
#endif''',4)
c=replace(c,'''  for (int i = 0; i < H; ++i) {
    int v = parent[i];
    for (int k = 0; k < d.n_sub; ++k) v -= net.l0w[std::size_t(d.sub[k]) * H + i];
    for (int k = 0; k < d.n_add; ++k) v += net.l0w[std::size_t(d.add[k]) * H + i];
    child[i] = wrap16(v);
  }''','''#if BT_FT_COMPACT_ROWS
  const std::int16_t* sub[2] = {}, *add[2] = {};
  if (d.n_sub < 0 || d.n_sub > 2 || d.n_add < 0 || d.n_add > 2)
    throw std::logic_error("BTNN: invalid feature delta");
  for (int k = 0; k < d.n_sub; ++k) sub[k] = feature_row(net, d.sub[k]);
  for (int k = 0; k < d.n_add; ++k) add[k] = feature_row(net, d.add[k]);
  for (int i = 0; i < H; ++i) {
    int v = parent[i];
    for (int k = 0; k < d.n_sub; ++k) v -= sub[k][i];
    for (int k = 0; k < d.n_add; ++k) v += add[k][i];
    child[i] = wrap16(v);
  }
#else
  for (int i = 0; i < H; ++i) {
    int v = parent[i];
    for (int k = 0; k < d.n_sub; ++k) v -= net.l0w[std::size_t(d.sub[k]) * H + i];
    for (int k = 0; k < d.n_add; ++k) v += net.l0w[std::size_t(d.add[k]) * H + i];
    child[i] = wrap16(v);
  }
#endif''')
c=replace(c,'''  for (int k = 0; k < NS; ++k) sub[k] = net.l0w.get() + std::size_t(d.sub[k]) * H;
  for (int k = 0; k < NA; ++k) add[k] = net.l0w.get() + std::size_t(d.add[k]) * H;''','''#if BT_FT_COMPACT_ROWS
  for (int k = 0; k < NS; ++k) sub[k] = feature_row(net, d.sub[k]);
  for (int k = 0; k < NA; ++k) add[k] = feature_row(net, d.add[k]);
#else
  for (int k = 0; k < NS; ++k) sub[k] = net.l0w.get() + std::size_t(d.sub[k]) * H;
  for (int k = 0; k < NA; ++k) add[k] = net.l0w.get() + std::size_t(d.add[k]) * H;
#endif''')
patch=''
for filename,new in [('nnue.hpp',h),('nnue.cpp',c)]:
 old=(base/filename).read_text()
 (out/filename).write_text(new)
 patch+=''.join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),'a/src/'+filename,'b/src/'+filename))
Path('BT-FT-COMPACT.patch').write_text(patch)
