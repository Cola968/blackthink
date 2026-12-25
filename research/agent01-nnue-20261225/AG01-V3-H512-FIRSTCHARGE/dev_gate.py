"""Independent frozen dev proxy gate; no games, Elo or training release here."""
import argparse,json,sys,statistics,random,math
from pathlib import Path
from collections import defaultdict
from night_plan import sha,need,validate_contract,GEN13,SEEDS
from run_night_train import check_live,verify_pack_meta
sys.path.insert(0,str(next(d for d in (Path(__file__).resolve().parents[1]/"e077-data-scale", Path(__file__).resolve().parents[1]/"E077-SCALE") if d.is_dir())))
from bnn_adapter import load_tools

def assess(base,arms,refs,games):
 n=len(refs);need(n>=2500 and len(base)==n and len(games)==n and all(len(a)==n for a in arms), 'common dev incomplete')
 bygame=defaultdict(list)
 for i,g in enumerate(games):bygame[g].append(i)
 need(len(bygame)>=100,'>=100 independent dev games required')
 diffs=[];result=[]
 for arm in arms:
  ds=[abs(a-r)-abs(b-r) for a,b,r in zip(arm,base,refs)];diffs.append(ds)
  change=sum(a!=b for a,b in zip(arm,base));delta=statistics.mean(ds)
  result.append(dict(mae_delta_vs_Gen13=delta,changed=change,mean_abs_eval_change=statistics.mean(abs(a-b) for a,b in zip(arm,base)),gate=change>=max(50,math.ceil(.1*n)) and statistics.mean(abs(a-b) for a,b in zip(arm,base))>=1 and delta<=-1))
 # 2 seeds paired on same dev game; cluster bootstrap not independent across seeds.
 grouped=[(sum((diffs[0][i]+diffs[1][i])/2 for i in ii),len(ii)) for ii in bygame.values()];rng=random.Random(74141);draw=[]
 for _ in range(4000):
  sample=rng.choices(grouped,k=len(grouped));draw.append(sum(x[0] for x in sample)/sum(x[1] for x in sample))
 draw.sort();ci=[draw[99],draw[3899]]
 return dict(overall_pass=all(x['gate'] for x in result) and ci[1]<0,seed_results=result,pooled_game_cluster_95ci=ci,dev_rows=n,dev_games=len(bygame),scope='correlated own Gen13-200k dev proxy only; no Elo')
def reference_check(a, lease, gate, data_hash):
 """Legacy full reference, or a separately reviewed V3 extension of the pinned panel."""
 ref=json.loads(a.dev_reference_receipt.read_text())
 need(ref.get('teacher_nodes')==200000 and ref.get('teacher_gen13_sha256')==GEN13
      and ref.get('scope')=='independent_dev_reference' and ref.get('whole_game_disjoint') is True,
      'reference receipt not independent/frozen')
 extra=(a.oracle_root,a.oracle_label_verify,a.oracle_verification)
 if not any(extra):
  need(ref.get('data_sha256')==data_hash,'reference SHA mismatch')
  return
 from oracle_reference import prepare,compute
 need(all(extra) and gate['source_scope']=='V3_NORMAL','incomplete or non-V3 extension')
 need(lease.get('oracle_verification_sha256')==sha(a.oracle_verification)
      and lease.get('oracle_independent_review_pass') is True,
      'missing coordinator binding to reviewed verification')
 report=json.loads(a.oracle_verification.read_bytes())
 root=a.oracle_root.resolve(strict=True)
 prepared=prepare(root,a.plan,a.oracle_label_verify,a.dev_reference_receipt,sha(a.gate))
 verified=compute(root,prepared)
 need(verified==report and verified['data_sha256']==data_hash,'extended reference mismatch')

def main():
 p=argparse.ArgumentParser();
 for name in ('plan','gate','rows','pack','dev-reference-receipt','dev-reference','gen13','bnns','receipts','trainer','exporter','packer','lease'):
  p.add_argument('--'+name,type=Path,required=True,nargs=2 if name in ('bnns','receipts') else None)
 for name in ('oracle-root','oracle-label-verify','oracle-verification'):
  p.add_argument('--'+name,type=Path)
 p.add_argument('--lease-sha',required=True);a=p.parse_args();L=json.loads(a.lease.read_text());check=lambda:check_live(L,a.lease,a.lease_sha);check()
 G=json.loads(a.gate.read_text());validate_contract(G,False);P=json.loads(a.plan.read_text());need(P['gate_sha256']==sha(a.gate),'plan/gate mismatch')
 required=dict(schema='BT-NIGHT-H512-DEV-LEASE-v1',agent_id='BT-AG01',coordinator='Ram Dotman',budget_eur=0,local_only=True,research_dev_authorized=True,champion_approved=False,production_approved=False,plan_sha256=sha(a.plan),gate_sha256=sha(a.gate),dev_reference_sha256=sha(a.dev_reference),pack_manifest_sha256=sha(a.pack/'manifest.json'),bnns=[sha(b) for b in a.bnns],export_receipts=[sha(r)for r in a.receipts]);need(all(L.get(k)==v for k,v in required.items()),'actual independent dev lease mismatch')
 need(sha(a.dev_reference_receipt)==G['new_dev_reference_receipt_sha256'] and sha(a.gen13)==GEN13,'reference pin mismatch')
 reference_check(a,L,G,sha(a.dev_reference));check()
 rows=[json.loads(l)for l in a.dev_reference.open()];need([r['id']for r in rows]==P['common_dev']['ordered_ids'],'reference order differs');need(all(r['actual_nodes']==200000 and r['label_exact'] is True and type(r['cp']) is int and abs(r['cp'])<30000 and r['game_id'] and r['fen'].count(' ')==5 for r in rows),'nonexact/mate/invalid dev reference');need(len(set(r['id']for r in rows))==len(rows),'duplicate dev identity')
 need(sha(a.rows)==G['rows_sha256']==P['rows_sha256'],'admitted row metadata changed')
 meta={r['id']:r for r in (json.loads(l)for l in a.rows.open()) if r['split']=='validation'}
 need(all(meta[r['id']]['game_id']==r['game_id'] for r in rows),'dev game identity mismatch')
 verify_pack_meta(a.pack,P['full'],P['common_dev'],G,sha(a.plan),L['pack_manifest_sha256'])
 nt,ex,pk=load_tools(a.trainer,a.exporter,a.packer);val=nt.load_split(a.pack,'validation')
 import chess
 for r,record in zip(rows,val):
  b=bytes(record);board=chess.Board(r['fen']);need(board.is_valid() and pk.pack_board(board,int.from_bytes(b[24:26],'little',signed=True),b[26],int.from_bytes(b[28:32],'little'))==b,'dev reference FEN does not match exact frozen record')
 need(len(val)==len(rows),'dev record count mismatch');nets=[ex.read_btnn(a.gen13)]
 for seed,b,r in zip(SEEDS,a.bnns,a.receipts):
  x=json.loads(r.read_text());need(x['seed']==seed and x['plan_sha256']==sha(a.plan) and x['file_sha256']==sha(b) and x['trained_steps']==P['steps'] and x['fidelity_export_grid']['max_abs_cp']<=1.1 and x['engine_cross_check']['positions']==16 and x['engine_cross_check']['mismatches']==0,'fixed final export gate missing');nets.append(ex.read_btnn(b))
 scores=[]
 for n in nets:
  check();scores.append([ex.ref_cp_fen(n,r['fen']) for r in rows]);check()
 print(json.dumps(assess(scores[0],scores[1:],[r['cp']for r in rows],[r['game_id']for r in rows]),indent=2))
if __name__=='__main__':main()
