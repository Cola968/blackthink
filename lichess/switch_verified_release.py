"""Atomically point the existing local Lichess config at an accepted release.

Windows owner-PC only for --apply. Does not stop/start any service, query
Lichess, expose credentials, or change matchmaking/challenge settings.
The operator must derive the manifest from real accepted calibration artifacts.
"""
import argparse,hashlib,json,os,stat,subprocess,tempfile
from pathlib import Path
from supervise_bot import exclusive_lock
from run_exclusive import verify_no_legacy_bot

def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def validate_manifest(m,engine,net):
    if (m.get("schema")!=1 or m.get("generation")!="N4" or
        m.get("engine_sha256")!=sha(engine) or m.get("net_sha256")!=sha(net)):
        raise ValueError("release identity differs from accepted manifest")
    for mode in ("fixed_nodes","time_control"):
        row=m.get("relative_acceptance",{}).get(mode,{})
        if row.get("verdict")!="H1 accepted (PASS)" or row.get("forfeits")!=0:
            raise ValueError("both corrected relative match gates and zero forfeits required")
    if m.get("export_gates_pass") is not True:
        raise ValueError("missing accepted export gate")
    for mode in ("fixed_nodes","time_control"):
        row=m["relative_acceptance"][mode]
        if row.get("engine_sha256")!=m["engine_sha256"] or row.get("net_sha256")!=m["net_sha256"]:
            raise ValueError("relative evidence does not bind this release")

    # Absolute Elo calibration is reported separately and never gates a
    # technically accepted Lichess release. An incomplete calibration may
    # not smuggle an Elo claim into the release manifest.
    reports=[m["relative_acceptance"]["fixed_nodes"],
             m["relative_acceptance"]["time_control"],m.get("export_report",{})]
    c=m.get("external_calibration")
    if c is not None:
        if not isinstance(c,dict) or c.get("complete") not in (True,False):
            raise ValueError("invalid external calibration status")
        for key,actual in (("engine_sha256",sha(engine)),("net_sha256",sha(net))):
            if key in c and c[key]!=actual:
                raise ValueError("external calibration identity differs from this release")
        if c.get("complete") is True:
            if c.get("engine_sha256")!=sha(engine) or c.get("net_sha256")!=sha(net):
                raise ValueError("completed external calibration must bind this release")
            reports.append(c)
        else:
            if any(k in c for k in ("elo","rating","rating_elo")):
                raise ValueError("incomplete external calibration cannot carry an Elo claim")
            if c.get("report_file") is not None or c.get("report_sha256") is not None:
                reports.append(c)

    # Bind original local reports, not copied headlines in the manifest.
    for row in reports:
        if not isinstance(row.get("report_file"),str) or not Path(row["report_file"]).is_absolute():
            raise ValueError("absolute local evidence file required")
        if sha(row["report_file"])!=row.get("report_sha256"):
            raise ValueError("evidence file hash mismatch")

def proposed_config(cfg,engine,net):
    import copy
    out=copy.deepcopy(cfg)
    ec=out.get("engine")
    if not isinstance(ec,dict) or ec.get("protocol","uci")!="uci" or ec.get("interpreter") or ec.get("engine_options"):
        raise ValueError("unsupported current engine configuration; inspect manually")
    ec["dir"]=str(engine.parent)
    ec["name"]=engine.name
    opts=ec.setdefault("uci_options",{})
    if not isinstance(opts,dict):raise ValueError("invalid uci_options")
    # Remove case aliases to prevent duplicate conflicting UCI settings.
    for k in list(opts):
        if k.lower() in ("evalfile","evalmode"):del opts[k]
    opts["EvalFile"]=str(net)
    opts["EvalMode"]="nnue"
    return out

def preflight(root,cfg,engine,net):
    import chess,chess.engine
    if any("\r" in str(p) or "\n" in str(p) for p in (engine,net)):
        raise ValueError("newline in paths")
    cwd=(root/(cfg["engine"].get("working_dir") or ".")).resolve()
    env={k:v for k,v in os.environ.items() if k not in ("LICHESS_BOT_TOKEN","LICHESS_TOKEN")}
    # Verify the explicit load acknowledgment, not merely a readyok handshake.
    r=subprocess.run([str(engine)],input=f"uci\nsetoption name EvalFile value {net}\nsetoption name EvalMode value nnue\nisready\nquit\n",
                     cwd=cwd,env=env,capture_output=True,text=True,timeout=20,check=True)
    lines=r.stdout.splitlines()
    if not ("uciok" in lines and "readyok" in lines and
        any(x.startswith("info string EvalFile loaded:") for x in lines) and
        not any("EvalFile rejected" in x for x in lines)):
        raise ValueError("explicit accepted-network load not confirmed")
    with chess.engine.SimpleEngine.popen_uci([str(engine)],cwd=cwd,env=env,timeout=15,stderr=subprocess.DEVNULL) as e:
        if not e.id.get("name","").startswith("Blackthink"):raise ValueError("not Blackthink")
        configured=cfg["engine"]["uci_options"]
        supported={name.lower() for name in e.options}
        for key in list(configured):
            if key.lower()=="go_commands" or key.lower() in supported:
                continue
            # This accepted N4 binary is single-threaded and exposes no
            # Threads option. Drop only the legacy no-op Threads=1 setting.
            if key.lower()=="threads" and configured[key]==1:
                del configured[key]
                continue
            raise ValueError(f"engine does not support configured UCI option: {key}")
        opts={k:v for k,v in configured.items() if k!="go_commands" and
            not chess.engine.Option(k,"",None,None,None,None).is_managed()}
        e.configure(opts)
        e.ping()
        for moves in ((),("e2e4",)):
            b=chess.Board()
            for uci in moves:b.push_uci(uci)
            if e.play(b,chess.engine.Limit(nodes=5000),game=object()).move not in b.legal_moves:
                raise ValueError("engine failed legal-move preflight")

def read_config(path):
    import yaml
    if path.is_symlink() or not path.is_file():raise ValueError("expected regular existing config.yml")
    raw=path.read_bytes()
    cfg=yaml.safe_load(raw.decode("utf-8-sig"))
    if not isinstance(cfg,dict):raise ValueError("invalid config")
    return raw,cfg

def commit_config(path,old,updated):
    import yaml
    data=yaml.safe_dump(updated,sort_keys=False,allow_unicode=True)
    if yaml.safe_load(data)!=updated:raise ValueError("config serialization mismatch")
    fd,tmp=tempfile.mkstemp(prefix=".blackthink-release-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        if os.name!="nt":os.chmod(tmp,stat.S_IMODE(path.stat().st_mode))
        if path.read_bytes()!=old:raise ValueError("config changed during preflight")
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("bot-root","engine","net","manifest"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--verified-idle",action="store_true",help="local owner has confirmed no active games, bot paused and calibration resource lease released")
    p.add_argument("--apply",action="store_true")
    a=p.parse_args()
    if a.apply and (os.name!="nt" or not a.verified_idle):
        p.error("apply requires Windows and explicit idle/resource confirmation")
    root=a.bot_root.resolve(strict=True);engine=a.engine.resolve(strict=True);net=a.net.resolve(strict=True)
    if not (root/"lichess-bot.py").is_file():p.error("not the existing bot checkout")
    manifest=json.loads(a.manifest.read_text())
    validate_manifest(manifest,engine,net)
    config=root/"config.yml"
    with exclusive_lock(root/".blackthink-supervisor.lock"):
        verify_no_legacy_bot()
        raw,cfg=read_config(config)
        updated=proposed_config(cfg,engine,net)
        preflight(root,updated,engine,net)
        validate_manifest(manifest,engine,net)
        if a.apply:
            commit_config(config,raw,updated)
            print("ACCEPTED N4 CONFIG SWITCHED; bot remains stopped. Start existing supervisor only after resource release.")
        else:print("N4 configuration and explicit UCI load verified; no config change or bot start.")
if __name__=="__main__":main()
