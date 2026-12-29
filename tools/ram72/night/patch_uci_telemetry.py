"""One exact source-only adapter: add final node/score/PV provenance after
Search::run without altering the move, search, evaluation, or options.
Run exclusively on private isolated source copy after verifying archive hash.
"""
import argparse,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--expect-sha256',required=True);a=p.parse_args()
f=Path(a.source)
raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==a.expect_sha256
old=b'    SearchResult r = search_.run(pos, hist, lim, [this](const std::string& s) { send(s); }, true);'
new=b'''    std::string ram_completed;
    SearchResult r = search_.run(pos, hist, lim, [this, &ram_completed](const std::string& s) {
      // Only a completed iteration emits seldepth; abort emits a newer PV with the older score.
      if (s.find(" seldepth ") != std::string::npos) {
        const auto at = s.find(" pv ");
        if (at != std::string::npos) {
          const auto start = at + 4, end = s.find(' ', start);
          ram_completed = s.substr(start, end == std::string::npos ? end : end - start);
        }
      }
      send(s);
    }, true);
    send("info string ram72 nodes " + std::to_string(r.nodes) + " score " + std::to_string(r.score) +
         " depth " + std::to_string(r.depth) + " completed " + (ram_completed.empty() ? std::string("none") : ram_completed) +
         " played " + (r.best == Move() ? std::string("none") : r.best.str()) +
         " hidden " + std::to_string(net_ ? net_->hidden : 0));'''
assert raw.count(old)==1
if b'\r\n' in raw:new=new.replace(b'\n',b'\r\n')
f.write_bytes(raw.replace(old,new))
print('original sha',a.expect_sha256,'instrumented sha',hashlib.sha256(f.read_bytes()).hexdigest())
