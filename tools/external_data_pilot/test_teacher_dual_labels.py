import tempfile,pathlib,unittest,hashlib,json
from types import SimpleNamespace
import chess
from pilot import strata,position,pack,key,canon,SOURCE,sha
from teacher_dual_labels import *
def write(p,x):
    p.write_text(canon(x)+"\n");return sha(p)
def make_row(b,line=1):
    m=next(iter(b.legal_moves)).uci()
    return {"source_prefix_sha256":"a"*64,"fen4":position(b),"network_key":key(pack(b,0,0)).hex(),"line":line,"strata":strata(b),"original_cp_white":25,"projected_cp_stm":25 if b.turn else -25,
            "selection":{"pv":m,"depth":25,"knodes":5000},"balanced_selection":{"input_candidate_sha256":"b"*64,"input_candidate_row":line,"source_kind":"conservative"}}
class TestDual(unittest.TestCase):
    def test_source_sign(self):
        b=chess.Board();b.push_uci("e2e4");x=make_row(b)
        check(x);x["projected_cp_stm"]=25
        with self.assertRaisesRegex(ValueError,"source sign"):check(x)
    def test_cost_metrics(self):
        m=metrics([(10,20,2500,100,"a","b"),(-10,20,5000,200,"a","a")])
        self.assertEqual(m["mae_cp"],20);self.assertEqual(m["bias_cp"],-20);self.assertEqual(m["actual_nodes"],7500);self.assertEqual(m["opposite_sign_fraction"],.5)
    def test_cluster_identity(self):
        b=chess.Board();x=plan_row(make_row(b),"calibration",1);b.push_uci("e2e4");y=plan_row(make_row(b,2),"evaluation",2)
        self.assertNotEqual(x["cluster"],y["cluster"]);self.assertEqual(y["history"],HISTORY)
    def test_prepare_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);b=chess.Board();rows=[]
            import random
            rng=random.Random(18)
            for i in range(40):
                if b.is_game_over():break
                rows.append(make_row(b,i+1));b.push(rng.choice(list(b.legal_moves)))
            f=p/"balanced.jsonl";f.write_text("".join(canon(x)+"\n" for x in rows));h=sha(f)
            rp=p/"report.json";rh=write(rp,{"schema":"BT_EXT_BALANCED_QUARANTINE_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"output_sha256":h,"trainable_rows":0,"source_prefix_sha256":"a"*64,"source_version":"SYNTHETIC","selected":len(rows)})
            a=SimpleNamespace(input=str(f),input_sha=h,report=str(rp),report_sha=rh,output=str(p/"p1"),per_split=20,seconds=30,seed="TEST")
            x=prepare(a);plan,_=verify_plan(p/"p1"/"plan.json",x["plan_sha256"])
            self.assertEqual(len({r["cluster"] for r in plan["rows"]}),len(plan["rows"]))
            a.output=str(p/"p2");self.assertEqual(x["plan_sha256"],prepare(a)["plan_sha256"])
            self.assertFalse(list((p/"p2").glob("*.btd")))
    def test_frame_receipt_and_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);s0={"sha":"1"*64,"report_sha":"2"*64};s1={"sha":"3"*64,"report_sha":"4"*64};s2={"sha":"5"*64,"report_sha":"6"*64}
            og={"base_report_sha256":s0["report_sha"],"base_candidate_sha256":s0["sha"],"recovery_report_sha256":s1["report_sha"],"recovery_candidate_sha256":s1["sha"],"continuation_report_sha256":s2["report_sha"],"continuation_candidate_sha256":s2["sha"]}
            rr={"schema":"BT_EXT_OVERNIGHT_CANDIDATES_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_license":"CC0-1.0","source_version":"SYNTHETIC","trainable_rows":0,"normalization_verified":False,"global_holdout_verified":False,"prior_tranche_reports":[],"candidate_sha256":"7"*64,"source_manifest_sha256":"8"*64,"source_candidate_sha256":"9"*64,"base_pool_sha256":s2["sha"],"prior_gate":og,"source_frame_offsets":[362414080],"source_frame_count":1,"accepted_kind":{"conservative":1},"new_candidates":1}
            rp=p/"overnight.json";rh=write(rp,rr)
            br={"source_version":"SYNTHETIC","overnight_report_chain":[rh],"input_sources":[s0,s1,s2,{"sha":"7"*64,"report_sha":rh,"rows":1,"kind_counts":{"overnight_conservative":1}}]}
            bindings=overnight_bindings(br,[(str(rp),rh)])
            b=chess.Board();b.push_uci("e2e4");x=make_row(b);del x["line"];del x["source_prefix_sha256"]
            x.update(kind="conservative",source_frame_offset=362414080,source_interior_row_index=3,source_decoded_row_offset=500,source_snapshot_etag="6b0fc34a-54046f32a",raw_line_sha256="a"*64,frame_raw_sha256="b"*64,frame_compressed_sha256="c"*64,window_sha256="d"*64)
            x["balanced_selection"]={"input_candidate_sha256":"7"*64,"input_candidate_row":1,"source_kind":"overnight_conservative","upstream_report_sha256":rh,"source_manifest_sha256":"8"*64}
            check(x,"a"*64,bindings);self.assertEqual(coord(x),"frame:362414080:3")
            row=plan_row(x,"evaluation",2,bindings)
            r1=plan_row(make_row(chess.Board()),"calibration",1)
            pp=p/"plan.json";ph=write(pp,{"schema":"BT_EXT_DUAL_LABEL_PLAN_V1","status":"QUARANTINE_NO_TRAINING","budgets":list(BUDGETS),"history_limitation":HISTORY,"trainable_rows":0,"source_prefix_sha256":"a"*64,"overnight_receipt_bindings":bindings,"rows":[r1,row]})
            self.assertEqual(len(verify_plan(pp,ph)[1]),2)
            for field,value in (("source_frame_offset",362414081),("raw_line_sha256","invalid"),("line",123),("source_snapshot_etag","bad")):
                with self.assertRaisesRegex(ValueError,"frame provenance"):check(dict(x,**{field:value}),"a"*64,bindings)
            with self.assertRaisesRegex(ValueError,"chain"):overnight_bindings(br,[])
    def test_duplicate_orbit(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);b=chess.Board("4k3/8/8/8/8/8/7P/4K3 w - - 0 1")
            r1=plan_row(make_row(b,1),"calibration",1)
            r2=plan_row(make_row(b.transform(chess.flip_horizontal),2),"evaluation",2)
            self.assertNotEqual(r1["cluster"],r2["cluster"])
            pp=p/"plan.json";ph=write(pp,{"schema":"BT_EXT_DUAL_LABEL_PLAN_V1","status":"QUARANTINE_NO_TRAINING","budgets":list(BUDGETS),"history_limitation":HISTORY,"trainable_rows":0,"source_prefix_sha256":"a"*64,"rows":[r1,r2]})
            with self.assertRaisesRegex(ValueError,"orbit duplicate"):verify_plan(pp,ph)
    def test_complete_gated_synthetic_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);b=chess.Board();r1=plan_row(make_row(b),"calibration",1);b.push_uci("e2e4");r2=plan_row(make_row(b,2),"evaluation",2)
            plan={"schema":"BT_EXT_DUAL_LABEL_PLAN_V1","status":"QUARANTINE_NO_TRAINING","budgets":list(BUDGETS),"history_limitation":HISTORY,"trainable_rows":0,"source_prefix_sha256":"a"*64,"rows":[r1,r2]}
            pp=p/"plan.json";ph=write(pp,plan)
            pins={}
            for role in ("binary","net","build_receipt"):
                f=p/role;f.write_text("SYNTHETIC-"+role);pins[role]={"path":f.name,"sha256":sha(f)}
            snap={"schema":"BT_OWN_TEACHER_SNAPSHOT_V1","repository":"Cola968/blackthink","own_engine":True,"source_commit":"b"*40,"snapshot_review_reference":"SYNTHETIC TEST ONLY","history_limitation":HISTORY,**pins}
            sp=p/"snapshot.json";sh=write(sp,snap)
            files=[]
            # Non-overlapping synthetic valid 25B keys.
            x=chess.Board();x.push_uci("d2d4");k=key(pack(x,0,0))
            for j,role in enumerate(sorted(KEY_ROLES)):
                f=p/("role"+str(j));f.write_text(k.hex()+"\n");files.append({"role":role,"path":f.name,"sha256":sha(f),"rows":1})
            scope={"schema":"BT_EXTERNAL_TEACHER_SCOPE_V1","plan_sha256":ph,"snapshot_sha256":sh,"explicit_non_protected_calibration_and_audit_authorized":True,"complete_protected_key_coverage_reviewed":True,"global_holdout_gate_passed":True,"protected_variants_complete":True,"independent_reviewer":"SYNTHETIC","authorization_reference":"SYNTHETIC","training_authorized":False,"exclusions":files}
            gp=p/"scope.json";gh=write(gp,scope)
            a=SimpleNamespace(plan=str(pp),plan_sha=ph,snapshot=str(sp),snapshot_sha=sh,scope=str(gp),scope_sha=gh,output=str(p/"commands"))
            self.assertEqual(command_manifest(a)["planned_jobs"],10)
            self.assertFalse(list((p/"commands").glob("*.btd")))
            all_labels=[]
            for row in (r1,r2):
                b=chess.Board(row["teacher_fen"]);m=next(iter(b.legal_moves)).uci();cp=13
                for budget in BUDGETS:
                    all_labels.append({"id":row["id"],"budget":budget,"actual_nodes":budget,"teacher_source_commit":snap["source_commit"],"teacher_binary_sha256":snap["binary"]["sha256"],"teacher_net_sha256":snap["net"]["sha256"],"plan_sha256":ph,"snapshot_sha256":sh,"scope_sha256":gh,"history_limitation":HISTORY,"teacher_fen":row["teacher_fen"],"fresh_process":True,"threads":1,"hash_mib":64,"score_perspective":"stm","score_cp_stm":cp,"score_cp_white":cp if b.turn else -cp,"elapsed_ns":100,"pv":[m],"bestmove":m})
            lp=p/"labels.jsonl";lp.write_text("".join(canon(x)+"\n" for x in all_labels))
            a.labels=str(lp);a.labels_sha=sha(lp);a.output=str(p/"import")
            self.assertEqual(label_import(a)["teacher_labels"],10);self.assertEqual(len((p/"import"/"dual_labels.jsonl").read_text().splitlines()),2)
            for field,value in (("actual_nodes",2499),("score_cp_white",999),("teacher_binary_sha256","c"*64)):
                bad=dict(all_labels[0],**{field:value})
                with self.assertRaises(ValueError):label_check(bad,r1,2500,snap,a)
            lp.write_text("".join(canon(x)+"\n" for x in all_labels+[all_labels[0]]));a.labels_sha=sha(lp);a.output=str(p/"duplicate")
            with self.assertRaisesRegex(ValueError,"duplicate"):label_import(a)
            scope["global_holdout_gate_passed"]=False;a.scope_sha=write(gp,scope);a.output=str(p/"nogate")
            with self.assertRaisesRegex(ValueError,"holdout"):command_manifest(a)
            scope["global_holdout_gate_passed"]=True;del scope["exclusions"][-1];a.scope_sha=write(gp,scope)
            with self.assertRaisesRegex(ValueError,"sealed"):command_manifest(a)
            a.snapshot_sha="0"*64
            with self.assertRaises(ValueError):command_manifest(a)
if __name__=="__main__":unittest.main()
