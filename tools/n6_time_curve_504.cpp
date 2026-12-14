#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <algorithm>
#include <chrono>
#include <cctype>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

static const std::wstring ENGINE = L"C:\\Users\\astad\\Documents\\Codex\\2026-12-06\\du-bist-f-r-unabh-ngige\\work\\blackthink-publish\\_references\\N5.1-C_R2-449H1-2026-12-13\\blackthink-n51.exe";
static const std::string SUITE = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/n51-night-2026-12-12/packages/Blackthink-N5-N6-Koenigssicherheit/tests/n5-recovery-504.csv";
static const std::string NET_A = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn";
static const std::string NET_H = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/n51-night-2026-12-12/n6pilot/runs/h512-scratch-25m.bnn";
static const std::string SYZYGY = "C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work/syzygy-345";

struct Row { std::string fen, category; };

std::string json_escape(const std::string& s) {
  std::string out; out.reserve(s.size() + 8);
  for (unsigned char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default: if (c < 0x20) { char b[7]; std::snprintf(b, sizeof(b), "\\u%04x", c); out += b; } else out += static_cast<char>(c);
    }
  }
  return out;
}

std::vector<std::string> split_csv(const std::string& line) {
  std::vector<std::string> fields; std::string cell; bool quoted = false;
  for (size_t i = 0; i < line.size(); ++i) {
    char c = line[i];
    if (quoted && c == '"' && i + 1 < line.size() && line[i+1] == '"') { cell += '"'; ++i; }
    else if (c == '"') quoted = !quoted;
    else if (c == ',' && !quoted) { fields.push_back(cell); cell.clear(); }
    else cell += c;
  }
  fields.push_back(cell); return fields;
}

std::vector<Row> read_suite() {
  std::ifstream in(SUITE, std::ios::binary); if (!in) throw std::runtime_error("cannot open 504 suite");
  std::string line; if (!std::getline(in, line)) throw std::runtime_error("empty suite");
  std::vector<Row> rows; std::set<std::string> unique;
  while (std::getline(in, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.empty()) continue;
    auto f = split_csv(line); if (f.size() < 2) throw std::runtime_error("bad CSV row");
    if (!unique.insert(f[0]).second) throw std::runtime_error("duplicate FEN in suite");
    rows.push_back({f[0], f[1]});
  }
  if (rows.size() != 504) throw std::runtime_error("expected 504 suite rows, got " + std::to_string(rows.size()));
  return rows;
}

struct Engine {
  PROCESS_INFORMATION pi{};
  HANDLE input = nullptr, output = nullptr;
  std::string pending;

  Engine() {
    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    HANDLE child_in_read = nullptr, child_out_write = nullptr;
    if (!CreatePipe(&child_in_read, &input, &sa, 0) || !SetHandleInformation(input, HANDLE_FLAG_INHERIT, 0)) throw std::runtime_error("stdin pipe failure");
    if (!CreatePipe(&output, &child_out_write, &sa, 0) || !SetHandleInformation(output, HANDLE_FLAG_INHERIT, 0)) throw std::runtime_error("stdout pipe failure");
    STARTUPINFOW si{}; si.cb = sizeof(si); si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = child_in_read; si.hStdOutput = child_out_write; si.hStdError = child_out_write;
    std::wstring command = L"\"" + ENGINE + L"\"";
    if (!CreateProcessW(ENGINE.c_str(), command.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi)) {
      CloseHandle(child_in_read); CloseHandle(child_out_write); CloseHandle(input); CloseHandle(output);
      throw std::runtime_error("CreateProcess failed: " + std::to_string(GetLastError()));
    }
    CloseHandle(child_in_read); CloseHandle(child_out_write);
  }

  ~Engine() { close(); }

  void send(const std::string& s) {
    std::string wire = s + "\n"; DWORD wrote = 0;
    if (!WriteFile(input, wire.data(), static_cast<DWORD>(wire.size()), &wrote, nullptr) || wrote != wire.size()) throw std::runtime_error("engine pipe write failed");
  }

  std::string read_line(std::chrono::seconds timeout) {
    auto deadline = Clock::now() + timeout;
    for (;;) {
      auto nl = pending.find('\n');
      if (nl != std::string::npos) {
        std::string line = pending.substr(0, nl); pending.erase(0, nl + 1);
        if (!line.empty() && line.back() == '\r') line.pop_back();
        return line;
      }
      if (Clock::now() >= deadline) throw std::runtime_error("UCI read timeout");
      DWORD avail = 0;
      if (!PeekNamedPipe(output, nullptr, 0, nullptr, &avail, nullptr)) throw std::runtime_error("engine pipe closed");
      if (avail) {
        char buf[8192]; DWORD got = 0; DWORD ask = std::min<DWORD>(avail, sizeof(buf));
        if (!ReadFile(output, buf, ask, &got, nullptr) || !got) throw std::runtime_error("engine pipe read failed");
        pending.append(buf, got);
      } else {
        if (WaitForSingleObject(pi.hProcess, 0) == WAIT_OBJECT_0) throw std::runtime_error("engine exited unexpectedly");
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
      }
    }
  }

  std::vector<std::string> until(const std::string& prefix, std::chrono::seconds timeout = std::chrono::seconds(30)) {
    std::vector<std::string> lines; auto deadline = Clock::now() + timeout;
    for (;;) {
      auto now = Clock::now(); if (now >= deadline) throw std::runtime_error("UCI timeout awaiting " + prefix);
      auto line = read_line(std::chrono::duration_cast<std::chrono::seconds>(deadline - now) + std::chrono::seconds(1));
      lines.push_back(line);
      if (line == prefix || line.rfind(prefix + " ", 0) == 0) return lines;
    }
  }

  std::vector<std::string> ready() { send("isready"); return until("readyok", std::chrono::seconds(120)); }

  void close() {
    if (input) {
      if (pi.hProcess && WaitForSingleObject(pi.hProcess, 0) != WAIT_OBJECT_0) {
        try { send("quit"); } catch (...) {}
        if (WaitForSingleObject(pi.hProcess, 5000) != WAIT_OBJECT_0) { TerminateProcess(pi.hProcess, 1); WaitForSingleObject(pi.hProcess, 5000); }
      }
      CloseHandle(input); input = nullptr;
    }
    if (output) { CloseHandle(output); output = nullptr; }
    if (pi.hThread) { CloseHandle(pi.hThread); pi.hThread = nullptr; }
    if (pi.hProcess) { CloseHandle(pi.hProcess); pi.hProcess = nullptr; }
  }
};

struct Result { std::string best, ponder, info; std::vector<std::string> iterations; double wall_ms = 0; };

std::string uci_search_info(const std::string& line) {
  std::istringstream is(line); std::vector<std::string> t; std::string s; while (is >> s) t.push_back(s);
  auto get = [&](const std::string& key) -> std::string { for (size_t i=0;i+1<t.size();++i) if(t[i]==key) return t[i+1]; return "null"; };
  std::string score_type = "null", score_value = "null";
  for (size_t i=0;i+2<t.size();++i) if(t[i]=="score") { score_type="\""+json_escape(t[i+1])+"\""; score_value=t[i+2]; break; }
  auto pv = std::find(t.begin(), t.end(), "pv"); std::ostringstream pv_json; pv_json << '[';
  if (pv != t.end()) { bool first=true; for (++pv; pv != t.end(); ++pv) { if (!first) pv_json << ','; first=false; pv_json << '\"' << json_escape(*pv) << '\"'; } }
  pv_json << ']';
  auto numeric = [&](const std::string& x) { return x == "null" ? x : x; };
  return "{\"depth\":"+numeric(get("depth"))+",\"seldepth\":"+numeric(get("seldepth"))+",\"nodes\":"+numeric(get("nodes"))+",\"nps\":"+numeric(get("nps"))+",\"time_ms\":"+numeric(get("time"))+",\"score_type\":"+score_type+",\"score\":"+score_value+",\"pv\":"+pv_json.str()+"}";
}

Result search(Engine& e, const Row& row, const std::string& go_command) {
  e.send("ucinewgame"); (void)e.ready();
  e.send("position fen " + row.fen);
  auto start = Clock::now(); e.send("go " + go_command);
  std::vector<std::string> lines;
  // Fixed-movetime searches are short; a generous per-line timeout also covers
  // regular game-clock searches without risking an integer-derived zero deadline.
  auto deadline = std::chrono::seconds(120);
  for (;;) {
    auto line = e.read_line(deadline); lines.push_back(line);
    if (line.rfind("bestmove ",0)==0) {
      Result r; r.wall_ms=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
      std::istringstream is(line); is >> line >> r.best; std::string p; if(is>>p && p=="ponder") is>>r.ponder;
      for (auto it=lines.rbegin();it!=lines.rend();++it) if(it->rfind("info depth ",0)==0) { r.info=*it; break; }
      for (const auto& seen : lines) if (seen.rfind("info depth ",0)==0) r.iterations.push_back(seen);
      if(r.best.empty()||r.info.empty()) throw std::runtime_error("incomplete UCI search result");
      return r;
    }
  }
}

bool already_done_clock(const fs::path& out, const std::string& net, int idx, const std::string& profile) {
  if (!fs::exists(out)) return false;
  std::ifstream in(out); std::string line;
  const std::string prefix = "\"net\":\"" + net + "\",\"index\":" + std::to_string(idx) + ",";
  const std::string tag = "\"profile\":\"" + profile + "\"";
  while (std::getline(in, line)) if (line.find(prefix) != std::string::npos && line.find(tag) != std::string::npos) return true;
  return false;
}

void run_clock_compare(Engine& e, const std::string& name, const std::vector<Row>& rows,
                       const fs::path& out, int limit, int clock_ms, const std::string& only_profile) {
  // With 30 moves to go, zero increment, and zero overhead, the engine's
  // hard limit is min(t, 3*t/30, t/3) = t/10.
  const int hard_limit_ms = std::max(1, clock_ms / 10);
  const std::string clock = "wtime " + std::to_string(clock_ms) + " btime " + std::to_string(clock_ms) +
                            " winc 0 binc 0 movestogo 30";
  for (int idx = 0; idx < limit; ++idx) {
    std::vector<std::string> order;
    if (only_profile == "paired") order = (idx % 2 == 0) ? std::vector<std::string>{"baseline", "tm07"}
                                                           : std::vector<std::string>{"tm07", "baseline"};
    else if (only_profile == "node-paired") order = (idx % 2 == 0) ? std::vector<std::string>{"baseline", "nodetm"}
                                                                     : std::vector<std::string>{"nodetm", "baseline"};
    else order = {only_profile};
    for (const auto& profile : order) {
      if (already_done_clock(out, name, idx, profile)) continue;
      e.send("setoption name TM07 value " + std::string(profile == "tm07" ? "1" : "0"));
      e.send("setoption name NodeTM value " + std::string(profile == "nodetm" ? "1" : "0"));
      (void)e.ready();
      auto r = search(e, rows[idx], clock);
      std::ofstream f(out, std::ios::binary | std::ios::app);
      if (!f) throw std::runtime_error("cannot append clock comparison JSONL");
      f << "{\"net\":\"" << json_escape(name) << "\",\"index\":" << idx
        << ",\"fen\":\"" << json_escape(rows[idx].fen) << "\",\"category\":\"" << json_escape(rows[idx].category)
        << "\",\"profile\":\"" << profile << "\",\"clock_ms\":" << clock_ms
        << ",\"moves_to_go\":30,\"move_overhead_ms\":0,\"threads\":1,\"hash_mb\":128,\"node_tm\":" << (profile == "nodetm" ? 1 : 0)
        << ",\"hard_limit_ms\":" << hard_limit_ms
        << ",\"wall_over_hard_ms\":" << std::max(0.0, r.wall_ms - hard_limit_ms)
        << ",\"bestmove\":\"" << json_escape(r.best) << "\",\"ponder\":";
      if (r.ponder.empty()) f << "null"; else f << "\"" << json_escape(r.ponder) << "\"";
      f << ",\"wall_ms\":" << r.wall_ms << ",\"info_line\":\"" << json_escape(r.info)
        << "\",\"search\":" << uci_search_info(r.info) << ",\"iterations\":[";
      for (std::size_t n = 0; n < r.iterations.size(); ++n) {
        if (n) f << ',';
        f << uci_search_info(r.iterations[n]);
      }
      f << "]}\n";
      f.flush(); if (f.fail()) throw std::runtime_error("clock comparison checkpoint write failed");
    }
    if ((idx + 1) % 25 == 0 || idx + 1 == static_cast<int>(rows.size()))
      std::cout << "clock checkpoint net=" << name << " position=" << idx + 1 << "/" << limit
                << " clock_ms=" << clock_ms << " profile=" << only_profile << std::endl;
  }
}

bool already_done(const fs::path& out, const std::string& net, int idx, int ms) {
  if (!fs::exists(out)) return false;
  std::ifstream in(out); std::string line;
  const std::string prefix = "\"net\":\"" + net + "\",\"index\":" + std::to_string(idx) + ",";
  const std::string budget = "\"movetime_ms\":" + std::to_string(ms) + ",";
  while (std::getline(in,line)) if(line.find(prefix)!=std::string::npos && line.find(budget)!=std::string::npos) return true;
  return false;
}

void run_net(const std::string& name, const std::string& net_path, const std::vector<Row>& rows, const fs::path& out,
             int limit, bool combo, bool clock_compare, int clock_ms, const std::string& clock_profile) {
  if (!fs::exists(net_path)) throw std::runtime_error("missing NNUE file: " + net_path);
  Engine e; e.send("uci"); auto uci=e.until("uciok");
  for (const auto& option : {"Threads","Hash","Move Overhead","OwnBook","EvalFile"}) {
    bool found=false; for(const auto& line:uci) if(line.rfind(std::string("option name ")+option,0)==0) found=true;
    if(!found) throw std::runtime_error(std::string("missing required UCI option: ")+option);
  }
  e.send("setoption name Threads value 1"); e.send("setoption name Hash value 128");
  e.send("setoption name Move Overhead value 0"); e.send("setoption name OwnBook value false");
  e.send("setoption name EvalFile value " + net_path);
  if (combo) {
    for (const auto& option : {"HistGravity","Futility","SEEPrune","TM07","ThreatOrdering","ThreatLMR","NodeTM","SyzygyPath","Syzygy50MoveRule"}) {
      bool found=false; for(const auto& line:uci) if(line.rfind(std::string("option name ")+option,0)==0) found=true;
      if(!found) throw std::runtime_error(std::string("missing combo UCI option: ")+option);
    }
    e.send("setoption name HistGravity value 1"); e.send("setoption name Futility value 1"); e.send("setoption name SEEPrune value 1");
    e.send("setoption name TM07 value 1"); e.send("setoption name ThreatOrdering value 1"); e.send("setoption name ThreatLMR value 1");
    e.send("setoption name NodeTM value 0"); e.send("setoption name SyzygyPath value " + SYZYGY); e.send("setoption name Syzygy50MoveRule value true");
  }
  auto ready=e.ready(); bool loaded=false, syzygy_loaded=false;
  for(const auto& line:ready) {
    if(line.find("EvalFile loaded")!=std::string::npos) loaded=true;
    if(line.find("SyzygyPath loaded")!=std::string::npos) syzygy_loaded=true;
  }
  if(!loaded) throw std::runtime_error("NNUE load confirmation absent for "+name);
  if(combo && !syzygy_loaded) throw std::runtime_error("Syzygy path load confirmation absent for combo profile");
  if (clock_compare) {
    if (!combo) throw std::runtime_error("--clock-compare requires --combo UCI profile");
    run_clock_compare(e, name, rows, out, limit, clock_ms, clock_profile);
    std::cout << "finished clock comparison net=" << name << std::endl;
    return;
  }
  const int budgets[]={50,100,200,500};
  for(int idx=0;idx<limit;++idx) for(int ms:budgets) {
    if(already_done(out,name,idx,ms)) continue;
    auto r=search(e,rows[idx],"movetime " + std::to_string(ms));
    std::ofstream f(out,std::ios::binary|std::ios::app); if(!f) throw std::runtime_error("cannot append output JSONL");
    f << "{\"net\":\""<<name<<"\",\"index\":"<<idx<<",\"fen\":\""<<json_escape(rows[idx].fen)<<"\",\"category\":\""<<json_escape(rows[idx].category)
      <<"\",\"movetime_ms\":"<<ms<<",\"move_overhead_ms\":0,\"threads\":1,\"hash_mb\":128,\"combo_profile\":"<<(combo?"true":"false")<<",\"syzygy_root\":"<<(combo?"true":"false")<<",\"bestmove\":\""<<json_escape(r.best)<<"\",\"ponder\":";
    if(r.ponder.empty()) f<<"null"; else f<<"\""<<json_escape(r.ponder)<<"\"";
    f<<",\"wall_ms\":"<<r.wall_ms<<",\"info_line\":\""<<json_escape(r.info)<<"\",\"search\":"<<uci_search_info(r.info)<<"}\n"; f.flush();
    if(f.fail()) throw std::runtime_error("checkpoint write failed");
    if(ms==500 && (idx+1)%25==0) std::cout<<"checkpoint net="<<name<<" position="<<idx+1<<"/"<<limit<<" best="<<r.best<<" info="<<r.info<<std::endl;
  }
  std::cout<<"finished net="<<name<<" rows="<<limit<<std::endl;
}

int main(int argc,char** argv) {
  try {
    std::string out_path="_n6-acceptance/time-curve-504.jsonl", only="", clock_profile="paired";
    int limit=504, clock_ms=30000; bool combo=false, clock_compare=false;
    for(int i=1;i<argc;++i) {
      std::string a=argv[i];
      if(a=="--output"&&i+1<argc) out_path=argv[++i];
      else if(a=="--net"&&i+1<argc) only=argv[++i];
      else if(a=="--limit"&&i+1<argc) limit=std::stoi(argv[++i]);
      else if(a=="--combo") combo=true;
      else if(a=="--clock-compare") clock_compare=true;
      else if(a=="--clock-ms"&&i+1<argc) clock_ms=std::stoi(argv[++i]);
      else if(a=="--clock-profile"&&i+1<argc) clock_profile=argv[++i];
      else throw std::runtime_error("usage: n6_time_curve_504 [--output path] [--net N5.1|H512-25M] [--limit 1..504] [--combo] [--clock-compare --clock-ms N --clock-profile paired|baseline|tm07]");
    }
    if(limit<1||limit>504) throw std::runtime_error("limit must be 1..504");
    if(clock_ms<1000||clock_ms>3600000) throw std::runtime_error("clock-ms must be 1000..3600000");
    if(clock_profile!="paired"&&clock_profile!="node-paired"&&clock_profile!="baseline"&&clock_profile!="tm07"&&clock_profile!="nodetm") throw std::runtime_error("unknown clock profile");
    auto rows=read_suite(); fs::path out(out_path); if(out.has_parent_path()) fs::create_directories(out.parent_path());
    if(only.empty()||only=="N5.1") run_net("N5.1",NET_A,rows,out,limit,combo,clock_compare,clock_ms,clock_profile);
    if(only.empty()||only=="H512-25M") run_net("H512-25M",NET_H,rows,out,limit,combo,clock_compare,clock_ms,clock_profile);
    if(!only.empty()&&only!="N5.1"&&only!="H512-25M") throw std::runtime_error("unknown net: "+only);
    return 0;
  } catch(const std::exception& e) { std::cerr<<"ERROR: "<<e.what()<<std::endl; return 1; }
}

