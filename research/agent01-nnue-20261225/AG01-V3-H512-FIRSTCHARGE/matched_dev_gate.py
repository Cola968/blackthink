"""E094 fixed 716 development proxy (teacher-selection reused), never independent Elo."""
from pathlib import Path
import argparse,sys,statistics,random,math,json
from matched_common import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'e077-data-scale'))
from bnn_adapter import load_tools

def assess(base,controls,candidates,refs,games):
 n=len(refs);need(n==len(base)==len(games)==716 and len(set(games))==716 and len(controls)==len(candidates)==2 and all(len(x)==n for x in controls+candidates),'fixed complete 716 one/game reference required')
 reports={}
 for name,baselines in (('matched20k',controls),('original_Gen13',[base,base])):
  ds=[];results=[]
  for seed,a,b in zip(SEEDS,candidates,baselines):
   d=[abs(x-r)-abs(y-r)for x,y,r in zip(a,b,refs)];ds.append(d);change=sum(x!=y for x,y in zip(a,b));mag=statistics.mean(abs(x-y)for x,y in zip(a,b));delta=statistics.mean(d);results.append(dict(seed=seed,mae_delta=delta,changed=change,mean_abs_eval_change=mag,gate=change>=max(50,math.ceil(.1*n))and mag>=1 and delta<=-1))
  paired=[(a+b)/2 for a,b in zip(*ds)];rng=random.Random(74141);draw=sorted(statistics.mean(rng.choices(paired,k=n))for _ in range(4000));ci=[draw[99],draw[3899]];reports[name]=dict(seed_results=results,pooled_game_cluster_95ci=ci,gate=all(x['gate']for x in results)and ci[1]<0)
 return dict(overall_pass=all(x['gate']for x in reports.values()),contrasts=reports,dev_rows=n,dev_games=n,scope='correlated own Gen13-200k development proxy reused in 40k teacher selection; no strength claim or independent final test')
def main():
 q=argparse.ArgumentParser()
 for n in ('bundle','original-plan','old-gate','label-gate','devref-gate','refdata','receipt','admission','lease','trainer','packer','exporter','gen13','engine','history','run-root'):q.add_argument('--'+n,type=Path,required=True)
 q.add_argument('--lease-sha',required=True);a=q.parse_args();L=read(a.lease);check=lambda:check_live(L,a.lease,a.lease_sha);check();P,R,packs,pair,refs=verify_inputs(a.bundle,a.original_plan,a.old_gate,a.label_gate,a.devref_gate,a.refdata,a.receipt,a.admission);need(sha(a.gen13)==GEN13 and sha(a.engine)==ENGINE and sha(a.history)==R['pins']['old_history_sha256'],'reference pins mismatch')
 required=dict(schema='BT-E094-MATCHED-H512-DEV-LEASE-v1',agent_id='BT-AG01',coordinator='Ram Dotman',budget_eur=0,local_only=True,research_dev_authorized=True,champion_approved=False,production_approved=False,admission_sha256=sha(a.admission),plan_sha256=R['control_plan_sha256'],fixed_reference_sha256=sha(a.refdata),dev_gate_sha256=sha(Path(__file__)));need(all(L.get(k)==v for k,v in required.items()),'actual independent dev lease mismatch')
 nt,ex,pk=load_tools(a.trainer,a.exporter,a.packer);hist={r['id']:r for r in readj(a.history)};byid={r['id']:r for r in pair};pos={id:i for i,id in enumerate(P['validation'])};import chess
 vals={arm:nt.load_split(q,'validation')for arm,q in packs.items()};need(all(len(v)==P['dev_count']for v in vals.values()),'full dev incomplete')
 for r in refs:
  need(r['actual_nodes']==200000 and r['label_exact'] is True and type(r['cp'])is int and abs(r['cp'])<30000 and r['id']in pos,'reference not exact');h0=hist[r['id']];m=byid[r['id']];need(h0['split']=='validation' and h0['true_fen']==r['fen'] and h0['game_sha256']==r['game_id']==m['game_id'] and h0['history_sha256']==m['state_id'] and h0['canonical_sha256']==m['canonical_id'],'reference state/game mismatch');board=chess.Board(r['fen']);need(board.is_valid(),'invalid reference FEN')
  for arm,val in vals.items():
   b=bytes(val[pos[r['id']]]);need(pk.pack_board(board,int.from_bytes(b[24:26],'little',signed=True),b[26],int.from_bytes(b[28:32],'little'))==b,'reference FEN does not match exact paired record')
 def scores(net):
  check();z=[ex.ref_cp_fen(net,r['fen'])for r in refs];check();return z
 bnns=[sha(a.run_root/f'seed{seed}-teacher{arm}'/'final-research.bnn') for seed,arm in ARM_ORDER];receipts=[sha(a.run_root/f'seed{seed}-teacher{arm}'/'FINAL-EXPORT-RECEIPT.json') for seed,arm in ARM_ORDER];need(L.get('bnns')==bnns and L.get('export_receipts')==receipts,'four fixed candidate/control hashes not bound');base=scores(ex.read_btnn(a.gen13));controls=[];candidates=[];bnns=[];receipts=[]
 for seed,arm in ARM_ORDER:
  out=a.run_root/f'seed{seed}-teacher{arm}';b=out/'final-research.bnn';rp=out/'FINAL-EXPORT-RECEIPT.json';x=read(rp);need(x['seed']==seed and x['arm']==arm and x['plan_sha256']==R['control_plan_sha256'] and x['admission_sha256']==sha(a.admission) and x['pack_manifest_sha256']==R['pack_manifest_sha256'][str(arm)] and x['file_sha256']==sha(b) and x['checkpoint_sha256']==sha(out/'checkpoint.pt') and x['trained_steps']==P['steps'] and x['fidelity_export_grid']['positions']==P['dev_count'] and x['fidelity_export_grid']['max_abs_cp']<=1.1 and x['engine_cross_check']['positions']==16 and x['engine_cross_check']['mismatches']==0,'fixed final Q3/parity receipt missing');bnns.append(sha(b));receipts.append(sha(rp));z=scores(ex.read_btnn(b));(controls if arm==20000 else candidates).append(z)
 need(L.get('bnns')==bnns and L.get('export_receipts')==receipts,'four fixed candidate/control hashes not bound');result=assess(base,controls,candidates,[r['cp']for r in refs],[r['game_id']for r in refs]);result.update(full_training_dev_rows=P['dev_count'],fixed_reference_sha256=sha(a.refdata),plan_sha256=R['control_plan_sha256'],fresh20k_controls_both_seeds=True);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
