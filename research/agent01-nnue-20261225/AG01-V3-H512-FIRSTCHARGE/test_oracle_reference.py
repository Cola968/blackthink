"""Synthetic V3 integration including real legal moves. No Blackthink assets or searches."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import chess

import dev_gate
from night_plan import digest, plan, sha
import oracle_reference as ref


def write(path, obj):
    path.write_bytes(ref.encode(obj) + b"\n")
    return sha(path)


def write_rows(path, rows):
    path.write_bytes(b"".join(ref.encode(r) + b"\n" for r in rows))
    return sha(path)


def fixture(root):
    """Minimum valid full-batch shape. All data and model identifiers are synthetic."""
    import itertools
    folder = root / "day25-expansion"
    adm = folder / "agent05-v3-normal-admitted"
    src = folder / "agent05-v3-normal-20k"
    dev = folder / "agent05-v3-normal-devref200k"
    for d in (adm, src, dev):
        d.mkdir(parents=True)
    records, histories, sparse, frozen = [], [], [], []
    def add(split, idx, moves, fen):
        game = digest(["synthetic",idx])
        canonical = digest(fen)
        key = digest([game, len(moves), canonical])
        row = dict(id=key, game_id=game, canonical_id=canonical, state_id=digest(moves),
                   split=split, fresh=True, protected=False, source_scope="V3_NORMAL",
                   source_run=ref.SOURCE, independently_released=True)
        records.append(row)
        if split == "test":
            return
        row.update(teacher_gen13_sha256=ref.GEN13, game_index=idx, actual_nodes=20000,
                   record_sha256=digest(["synthetic record",idx]), label_exact=True)
        histories.append(dict(id=key, history_moves=moves, history_sha256=row["state_id"],
                              true_fen=fen, canonical_sha256=canonical, game_index=idx,
                              game_sha256=game, split=split))
        if split == "validation" and len(sparse)<768:
            sparse.append(dict(id=key,game_id=game,fen=fen,cp=idx%23,actual_nodes=200000,label_exact=True))
            frozen.append(dict(id=key,game_id=game,history_sha256=row["state_id"]))
    # Train and test identities are opaque metadata. The extension must never try to replay either.
    for i in range(10112+64):
        add("train" if i<10112 else "test",i,["opaque",i],f"unavailable-{i}")
    seen=set()
    for seq in itertools.product(range(20),range(20),range(20)):
        board=chess.Board()
        moves=[]
        for i in seq:
            legal=sorted(board.legal_moves,key=lambda m:m.uci())
            m=legal[i%len(legal)]
            moves.append(m.uci())
            board.push(m)
        fen=board.fen(en_passant="fen")
        if fen not in seen:
            add("validation",20000+len(seen),moves,fen)
            seen.add(fen)
        if len(seen)==2500:
            break
    assert len(seen)==2500
    lv_path=root/"synthetic-label.json"
    dv_path=root/"synthetic-dev.json"
    lv=write(lv_path,dict(independent_replay=True,status="LABEL_PACK_REVIEW_PENDING",
        full_history_sha256=write_rows(src/"FULL-HISTORY.jsonl",histories),
        new_dev_reference_plan_sha256=write_rows(src/"DEV-REFERENCE-PLAN.jsonl",frozen)))
    dv=write(dv_path,dict(scope="independent_dev_reference",independent_replay=True,
        status="DEV_REFERENCE_REVIEW_PENDING",label_verify_sha256=lv,teacher_nodes=200000,
        data_sha256=write_rows(dev/"DEV-REFERENCE.jsonl",sparse),whole_game_disjoint=True,
        training_authorized=False,teacher_gen13_sha256=ref.GEN13,rows=len(sparse),
        actual_nodes=len(sparse)*200000,excluded={}))
    gate=dict(schema="BT-NIGHT-H512-INPUT-v1", source_scope="V3_NORMAL",source_run=ref.SOURCE,
        teacher_gen13_sha256=ref.GEN13,teacher_nodes=20000,synthetic_only=False,
        production_approved=False,champion_approved=False,global_historical_clearance=False,
        protected_test_used=False,independent_source_release=True,full_history_replay_pass=True,
        labels_quality_pass=True,research_training_authorized=True,new_dev_frozen=True,
        new_test_frozen=True,new_independent_dev_reference_frozen=True,
        exclusions_checked_for_research_scope=True,source_gate_sha256=digest("fixture"),
        label_gate_sha256=lv,new_dev_reference_receipt_sha256=dv,
        new_test_receipt_sha256=digest("test"),rows_sha256=write_rows(adm/"ROWS.jsonl",records))
    gate_path=adm/"H512-INPUT-GATE.json"
    gate_sha=write(gate_path,gate)
    plan_path=root/"synthetic-plan.json"
    p=plan(records,gate,False)
    p.update(gate_sha256=gate_sha,rows_sha256=gate["rows_sha256"])
    write(plan_path,p)
    return (root,plan_path,lv_path,dv_path,gate_sha),gate


HEADER="position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n"


def fake_driver(command,input,**kwargs):
    output=[HEADER]
    for line in input.decode().splitlines():
        index,*moves=line.split()
        b=chess.Board()
        for uci in moves:
            b.push_uci(uci)
        m=next(iter(b.legal_moves))
        output.append(f"{index}\t200000\t6\t{m.uci()}\t-31\t19\n")
    return SimpleNamespace(stdout="".join(output).encode(),stderr=b"",returncode=0)


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.args,cls.gate=fixture(cls.root)
        cls.prepared=ref.prepare(*cls.args)

    def test_original_thresholds_for_full_panel(self):
        games = [i//5 for i in range(2500)]
        result = dev_gate.assess([0]*2500, [[3]*2500, [4]*2500], [8]*2500, games)
        self.assertTrue(result["overall_pass"])
        one_seed = dev_gate.assess([0]*2500, [[3]*2500, [0]*2500], [8]*2500, games)
        self.assertFalse(one_seed["overall_pass"])

    def test_existing_small_panel_is_incomplete(self):
        with self.assertRaisesRegex(ValueError,"common dev incomplete"):
            dev_gate.assess([0]*768,[[1]*768]*2,[2]*768,list(range(768)))

    def test_frozen_plan(self):
        spec,ids,old,missing=self.prepared
        self.assertEqual((len(ids),len(old),len(missing)),(2500,768,1732))
        self.assertEqual(spec["extra_node_cap"],346400000)
        self.assertEqual([x["id"] for x in missing],[k for k in ids if k not in old])
        self.assertFalse(spec["training_authorized"])

    def test_invalid_frozen_inputs(self):
        root,p,lv,dv,gs=self.args
        with self.assertRaisesRegex(ValueError,"admission"):
            ref.prepare(root,p,lv,dv,"0"*64)
        with self.assertRaisesRegex(ValueError,"input pins"):
            ref.prepare(root,p,dv,lv,gs)
        wrong=ref.read(p)
        wrong["common_dev"]["ordered_ids"].reverse()
        write(root/"wrong",wrong)
        with self.assertRaisesRegex(ValueError,"changed AG01 plan"):
            ref.prepare(root,root/"wrong",lv,dv,gs)

    def test_illegal_history_and_duplicate_ids(self):
        folder=self.root/"day25-expansion"
        s=folder/"agent05-v3-normal-20k"
        ids=self.prepared[1]
        rows=ref.keyed(ref.lines(folder/"agent05-v3-normal-admitted/ROWS.jsonl"))
        hist=ref.keyed(ref.lines(s/"FULL-HISTORY.jsonl"))
        frozen=ref.lines(s/"DEV-REFERENCE-PLAN.jsonl")
        subset=list(self.prepared[2].values())
        for part in (subset[:-1],subset[1:]+subset[:1],subset[:-1]+subset[:1]):
            with self.assertRaises(ValueError):
                ref.align(ids,rows,hist,part,frozen)
        with self.assertRaisesRegex(ValueError,"membership"):
            ref.align(ids[:-1]+[next(iter(rows))],rows,hist,subset,frozen)
        h=hist[ids[0]]
        h["true_fen"]=chess.STARTING_FEN
        with self.assertRaisesRegex(ValueError,"FEN mismatch"):
            ref.align(ids,rows,hist,subset,frozen)
        h["history_moves"][0]="0000"
        with self.assertRaisesRegex(ValueError,"history"):
            ref.align(ids,rows,hist,subset,frozen)

    def test_teacher_failure_modes(self):
        b=self.prepared[3][:1]
        raw=fake_driver([],ref.request_bytes(0,b)).stdout.decode()
        self.assertEqual(ref.decode(raw,0,b)[0]["cp"],-31)
        fields=raw.splitlines()[1].split("\t")
        for idx,bad in [(0,"1"),(1,"199999"),(2,"1"),(3,"0000"),(4,"30000"),(5,"-1")]:
            row=fields.copy()
            row[idx]=bad
            with self.assertRaises(ValueError):
                ref.decode(HEADER+"\t".join(row)+"\n",0,b)
        for malformed in (HEADER,raw+raw.splitlines()[1]+"\n",raw.replace("score","wrong")):
            with self.assertRaises(ValueError):
                ref.decode(malformed,0,b)

    def test_original_and_partial_extensions(self):
        a=SimpleNamespace(dev_reference_receipt=self.args[3],oracle_root=None,
                          oracle_label_verify=None,oracle_verification=None)
        oldhash=ref.read(self.args[3])["data_sha256"]
        dev_gate.reference_check(a,{},self.gate,oldhash)
        with self.assertRaisesRegex(ValueError,"SHA mismatch"):
            dev_gate.reference_check(a,{},self.gate,digest("wrong"))
        a.oracle_root=self.root
        with self.assertRaisesRegex(ValueError,"incomplete"):
            dev_gate.reference_check(a,{},self.gate,oldhash)

    def test_end_to_end_and_resume(self):
        spec,ids,old,missing=self.prepared
        root=self.root
        out=root/"day25-expansion"/ref.OUTPUT
        for path in (root/"gen17-night/deep_teacher_history",root/"gen17-recovery/gen13-c0.bnn"):
            path.parent.mkdir()
            path.write_bytes(b"NONEXECUTABLE TEST SENTINEL")
        def test_sha(p):
            if p==root/"gen17-recovery/gen13-c0.bnn":
                return ref.GEN13
            if p==root/"gen17-night/deep_teacher_history":
                return ref.DRIVER
            return sha(p)
        # Real pins are never changed outside this isolated process. Never execute an engine.
        with patch.object(ref,"sha",side_effect=test_sha), \
             patch.object(ref.subprocess,"run",side_effect=fake_driver) as run, \
             patch.object(ref.shutil,"disk_usage",return_value=SimpleNamespace(total=10**10,free=8*10**9)):
            with self.assertRaises(ValueError):
                ref.compute(root,self.prepared,True)
            lease=root/"synthetic-lease.json"
            auth=dict(schema="BT-ORACLE-DEV-LEASE-v1",coordinator="Ram Dotman",review_by="AG07",
                      budget_eur=0,local_only=True,threads=1,dev_completion_authorized=True,
                      training_authorized=False,champion_approved=False,production_approved=False,
                      machine_lease_id="synthetic",expires_utc="2000-01-01T00:00:00Z",
                      spec_sha256=digest(spec),out=str(out.resolve()))
            with self.assertRaisesRegex(ValueError,"expired"):
                ref.compute(root,self.prepared,True,lease,write(lease,auth))
            self.assertEqual(run.call_count,0)
            auth["expires_utc"]="2099-01-01T00:00:00Z"
            proof=write(lease,auth)
            executed=ref.compute(root,self.prepared,True,lease,proof)
            self.assertEqual(run.call_count,55)
            self.assertEqual(executed["extra_actual_nodes"],346400000)
            ref.compute(root,self.prepared,True,lease,proof)
            self.assertEqual(run.call_count,55)
            result=ref.compute(root,self.prepared)
            final=out/"FULL-DEV.jsonl"
            r=ref.lines(final)
            self.assertEqual([x["id"] for x in r],ids)
            self.assertEqual([x for x in r if x["id"] in old],[old[k] for k in ids if k in old])
            self.assertEqual(sum(x["cp"]==-31 for x in r),1732)
            self.assertEqual(result["mode"],"verify")
            self.assertEqual(result["total_actual_nodes"],500000000)
            verify=root/"independent-recheck.json"
            review=dict(oracle_independent_review_pass=True,oracle_verification_sha256=write(verify,result))
            a=SimpleNamespace(plan=self.args[1],gate=root/"day25-expansion/agent05-v3-normal-admitted/H512-INPUT-GATE.json",
                oracle_root=root,oracle_label_verify=self.args[2],dev_reference_receipt=self.args[3],oracle_verification=verify)
            with self.assertRaisesRegex(ValueError,"coordinator"):
                dev_gate.reference_check(a,{},self.gate,sha(final))
            dev_gate.reference_check(a,review,self.gate,sha(final))
            with self.assertRaisesRegex(ValueError,"extended reference"):
                dev_gate.reference_check(a,review,self.gate,sha(verify))
            self.assertEqual(run.call_count,55)
            # Simulate lost final output, then a prefix-only run. Verify cannot repair files.
            final.unlink()
            (out/"RAW-001728.json").unlink()
            with self.assertRaisesRegex(ValueError,"verify cannot"):
                ref.compute(root,self.prepared)
            ref.compute(root,self.prepared,True,lease,proof)
            self.assertEqual(run.call_count,56)
            self.assertEqual(sha(final),result["data_sha256"])
            (out/".pending-search").touch()
            with self.assertRaisesRegex(ValueError,"partial"):
                ref.compute(root,self.prepared,True,lease,proof)
            (out/".pending-search").unlink()
            record=out/"RAW-000000.json"
            write(record,{**ref.read(record),"input_sha256":digest("tampered")})
            with self.assertRaisesRegex(ValueError,"receipt mismatch"):
                ref.compute(root,self.prepared)
            self.assertEqual(run.call_count,56)


if __name__=="__main__":
    unittest.main()
