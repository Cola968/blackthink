"""E077 prospective bounded fixed-final BTNN export. Actual runtime smoke uses only synthetic H16 tensors."""
from pathlib import Path
import ast,hashlib,inspect,json,struct,subprocess,re,shutil,tempfile,sys
from scale_plan import sha,need,GEN13,INIT,TRAINER,ENGINE,BATCH
EXPORTER="67a866f29b597d46b31ee6644d28d1d4f9406b7d2a793845b2fd868f9927dde0"
PACKER="26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553"
def load_tools(trainer,exporter,packer):
    need(sha(trainer)==TRAINER and sha(exporter)==EXPORTER and sha(packer)==PACKER,"pinned export tool mismatch")
    sys.path.insert(0,str(Path(trainer).resolve().parent))
    import nnue_train as nt,nnue_export as ex,nnue_pack as pk
    need(Path(nt.__file__).resolve()==Path(trainer).resolve()and Path(ex.__file__).resolve()==Path(exporter).resolve()and Path(pk.__file__).resolve()==Path(packer).resolve(),"import source mismatch")
    return nt,ex,pk
def writer_from_pinned(ex):
    """Same pinned serializer except single path-write -> bounded stream-write.
    Deliberately fail if the source shape changes; avoid a second full raw BNN file.
    """
    s=inspect.getsource(ex.write_btnn)
    old="Path(path).write_bytes(bytes(h) + payload)";new="path.write(bytes(h) + payload)"
    need(s.count(old)==1,"unknown serializer output interface")
    ast.parse(s.replace(old,new))
    ns=dict(ex.__dict__);exec(compile(s.replace(old,new),"<exact-pinned-writer-stream-adapter>","exec"),ns)
    return ns["write_btnn"]
def explicit_engine_parity(engine,net_path,fens,expected,hidden,timeout=60):
    # Engine executable has no adjacent default network (isolated copy).
    need(Path(engine).parent!=Path(net_path).parent,"isolated engine directory required")
    cmds="setoption name Threads value 1\nsetoption name Hash value 1\nsetoption name EvalMode value nnue\nsetoption name EvalFile value "+str(net_path.resolve())+"\nisready\n"
    cmds+="".join("position fen "+f+"\neval\n"for f in fens)+"quit\n"
    proc=subprocess.run([str(engine)],input=cmds,text=True,capture_output=True,timeout=timeout)
    lines=proc.stdout.splitlines();need(proc.returncode==0,"C++ engine nonzero exit")
    need(lines.count(f"info string EvalFile loaded: hidden {hidden}")==1 and "readyok"in lines and not any("EvalFile rejected" in l for l in lines),"engine did not explicitly load expected synthetic/final network")
    actual=[]
    for l in lines:
        if l.startswith("info string eval ")and not l.startswith("info string eval classical "):
            m=re.fullmatch(r"info string eval (-?\d+) \(side to move, NNUE\)",l)
            need(m is not None,"unexpected non-NNUE or hybrid evaluation")
            actual.append(int(m.group(1)))
    need(len(actual)==len(fens),"missing/excess engine output")
    need(actual==expected,"engine integer evaluation mismatch")
    return {"positions":len(fens),"mismatches":0,"loaded_hidden":hidden}
def isolated_engine_copy(engine,directory):
    need(sha(engine)==ENGINE,"incorrect engine binary")
    d=Path(directory);d.mkdir();dest=d/"blackthink";shutil.copyfile(engine,dest);dest.chmod(0o700)
    need(sha(dest)==ENGINE and not (d/"blackthink.bnn").exists(),"isolated engine copy mismatch")
    return dest
def verify_fens(fens,val,pk,expected_ids=None):
    """Cross-check first 16 frozen dev rows. Full-state FEN provided, never inferred from BTDATA1."""
    import chess
    need(len(fens)==16 and len(val)>=16,"exact 16 dev FEN proof required")
    need(len(set(r["fen"]for r in fens))==16,"duplicate parity FEN")
    if expected_ids is not None:need([r["id"]for r in fens]==expected_ids[:16],"dev FEN order mismatch")
    for idx,r in enumerate(fens):
        fen=r["fen"];need("\n"not in fen and "\r"not in fen and len(fen.split())==6,"invalid exact FEN")
        board=chess.Board(fen);need(board.is_valid(),"invalid parity-FEN board")
        record=bytes(val[idx]);score=int.from_bytes(record[24:26],"little",signed=True);wdl=record[26];gid=int.from_bytes(record[28:32],"little")
        need(pk.pack_board(board,score,wdl,gid)==record,"parity FEN/BTDATA bytes differ")
    return [r["fen"]for r in fens]
def export_verified(store,expected_cfg,expected_step,val,fens,engine,nt,ex,pk,synthetic=False,expected_ids=None,check_lease=lambda:None,expected_checkpoint_sha=None):
    """Atomic final BNN publish under Store guard. All actual Q3 and C++ parity gates precommit."""
    import numpy as np,torch
    check_lease();need(expected_cfg.get("arch")=="BT-A2" and expected_cfg.get("bucket_scheme")==1 and expected_cfg.get("qat") is True,"only exact A2 scheme1 QAT")
    H=expected_cfg["hidden"];need((synthetic and H==16 and expected_step==0)or(not synthetic and H==512 and expected_step>0),"synthetic vs actual mode mismatch")
    need(synthetic or isinstance(expected_checkpoint_sha,str)and len(expected_checkpoint_sha)==64,"real export must pin final checkpoint SHA")
    fens=verify_fens(fens,val,pk,expected_ids);report={};mem={}
    def checkpoint(p):
        digest=sha(p);need(expected_checkpoint_sha is None or digest==expected_checkpoint_sha,"fixed final checkpoint SHA mismatch")
        s=torch.load(p,map_location="cpu",weights_only=True)
        need(s["step"]==expected_step and s["config"]==expected_cfg and isinstance(s["optimizer"],dict)and {"state","param_groups"}<=s["optimizer"].keys(),"not fixed complete checkpoint")
        if not synthetic:
            need(s["optimizer"]["state"] and all(int(v["step"])==expected_step for v in s["optimizer"]["state"].values()),"final optimizer step mismatch")
        net=nt.BTNet(H,expected_cfg["seed"],qat=True,arch=2,scheme=1);net.load_state_dict(s["model"],strict=True)
        sd=s["model"];need(set(sd)=={"ft.weight","b0","w1","b1"} and bool(torch.all(sd["ft.weight"][-1]==0)) and all(bool(torch.isfinite(v).all())for v in sd.values()),"invalid model tensors or padding")
        q=ex.quantise(sd,scheme=1);q.provenance=bytes.fromhex(expected_cfg["pack_manifest_sha256"])
        q.check_bounds();mem.update(net=net,q=q,checkpoint_sha256=digest);return s
    def write(p,f):
        need(sha(p)==mem["checkpoint_sha256"],"checkpoint changed between validation and export")
        digest=writer_from_pinned(ex)(mem["q"],f);mem["internal_checksum"]=digest
    def verify(path):
        check_lease();q=ex.read_btnn(path);prior=mem["q"]
        need(q.hidden==H and q.nf==6144 and q.arch==2 and q.scheme==1 and not q.mirrored and q.provenance==prior.provenance,"invalid restored export header/provenance")
        need(all(np.array_equal(getattr(q,k),getattr(prior,k))for k in ("w0","b0","w1","b1")),"restored integer parameters differ")
        buf=path.read_bytes();need(buf[56:88].hex()==mem["internal_checksum"],"internal hash mismatch")
        # No sampling of the common dev set. Keep bounded validation batches on CPU.
        fid=ex.float_vs_quantised(mem["net"],q,val,limit=len(val),batch=128,forward="grid")
        ptq=ex.float_vs_quantised(mem["net"],q,val,limit=len(val),batch=128,forward="plain")
        need(fid["positions"]==len(val) and fid["max_abs_cp"]<=1.1,"Q3 FID gate failed")
        expected=[ex.ref_cp_fen(q,f)for f in fens]
        with tempfile.TemporaryDirectory(dir=store.dir,prefix=".e077-engine-")as tmp:
            dest=isolated_engine_copy(engine,Path(tmp)/"engine")
            parity=explicit_engine_parity(dest,path,fens,expected,H)
        check_lease();report.update(scope="SYNTHETIC H16 ONLY, never a project/playing-strength result" if synthetic else "RESEARCH ONLY fixed final H512; no Elo/Champion",trained_steps=expected_step,checkpoint_sha256=mem["checkpoint_sha256"],file_sha256=sha(path),checksum=mem["internal_checksum"],hidden=H,arch="BT-A2",bucket_scheme=1,pack_manifest_sha256=expected_cfg["pack_manifest_sha256"],fidelity_export_grid=fid,float_vs_quantised_validation=ptq,q3_gates={"Q3_FID_max_abs_cp_le_1.1":True,"Q3_PTQ_mean_le_5_max_le_60 (binding only without QAT)":ptq["mean_abs_cp"]<=5 and ptq["max_abs_cp"]<=60},engine_cross_check=parity,integer_parameter_restore_exact=True,engine_cp_distinct=len(set(expected)),production_approved=False,champion_approved=False)
    receipt=store.publish_final(write,checkpoint,verify)
    need(sha(store.dir/"final-research.bnn")==report["file_sha256"],"postcommit file hash mismatch")
    report["storage_receipt"]=receipt
    return report
