#!/usr/bin/env python3
"""Independent terminal V3-label-only replay. Does not launch teachers or train."""
import argparse,collections as C,csv,hashlib,io,json,os,struct
from pathlib import Path
import chess
from verify_normal import key,canon,h,sha,need,jl,readj,GOAL,RUN as SOURCE,NET
RUN='AG05-V3-NORMAL-20K-LABEL-20261225';NODES=20000;BATCH=128;DRIVER='a09195bba48282363ce581afcaa6a777d55f6761ab4fbd46058f56bdacda34d1'
PINS={'gen17-recovery/gen13-c0.bnn':NET,'gen17-night/deep_teacher_history':'4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c','gen17-night/deep_teacher_history.cpp':'13a05a8a66de699523c39cc671a3bfe3d2a92819ea3cf65ef5c31fcf9105410e','gen17-pipeline-audit-20261225/tools/nnue_pack.py':'26bcb373825c06a922416d7607b8913109126fb4b74288adf60acb6bdef97553'}
def board_of(hist):
 b=chess.Board()
 for u in hist:
  m=chess.Move.from_uci(u);need(m in b.legal_moves and not b.is_game_over(claim_draw=False),'illegal historical move');b.push(m)
 return b
def record(b,cp,idx):
 pcs=sorted(b.piece_map().items());need(2<=len(pcs)<=32 and -1000<=cp<=1000 and 0<=idx<2**32,'pack inputs');nib=bytearray(16)
 for i,(_,p)in enumerate(pcs):nib[i//2]|=((0 if p.color else 6)+p.piece_type-1)<<(4*(i%2))
 z=struct.pack('<Q16shBBI',int(b.occupied),bytes(nib),cp,255,int(not b.turn),idx);need(len(z)==32,'record size');return z
def unpack(z):
 occ,nib,cp,wdl,stm,idx=struct.unpack('<Q16shBBI',z);sqs=[s for s in range(64)if occ>>s&1];pcs={}
 for i,s in enumerate(sqs):
  k=(nib[i//2]>>(4*(i%2)))&15;need(k<=11,'record nibble');pcs[s]=chess.Piece(k%6+1,k<6)
 return pcs,cp,wdl,stm,idx
def label_rows(raw,entries,hists):
 rr=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'));need(len(rr)==len(entries),'teacher row count');out=[]
 for (i,q),z in zip(entries,rr):
  need(set(z)=={'position','actual_nodes','depth','bestmove','score','search_ns'}and int(z['position'])==i,'teacher position order');nodes=int(z['actual_nodes']);d=int(z['depth']);score=int(z['score']);ns=int(z['search_ns']);b=board_of(hists[q['id']]);need(0<nodes<=NODES and d>=0 and ns>=0 and chess.Move.from_uci(z['bestmove'])in b.legal_moves,'teacher telemetry/legal move');status='nonexact_or_depth'if nodes!=NODES or d<2 else 'mate'if abs(score)>=31872 else 'accepted';out.append(dict(id=q['id'],status=status,actual_nodes=nodes,depth=d,bestmove=z['bestmove'],score=score,search_ns=ns))
 return out
def source(root,receipt):
 src=root/'day25-expansion/agent05-v3-normal';r=json.load(open(receipt));need(r['independent_replay']is True and r['source_run']==SOURCE and r['status']=='SOURCE_GATE_REVIEW_PENDING'and r['source_count_pass']is True and r['counts']==GOAL and not r['training_authorized']and not r['labels_authorized'],'source independent pass');ns={f'RAW-{b:06d}.json'for b in range(0,18000,32)}|{'CONTRACT.json','HOLDOUT.jsonl','JOBS.jsonl','FROZEN-SOURCE-ROWS.jsonl','SOURCE-REPORT.json'};need(len(ns)==568 and {p.name for p in src.iterdir()}==ns|{'PRESELECTION-SUPPLY.json'}and all(p.is_file()and not p.is_symlink()for p in src.iterdir()),'source complete exact files');hs={n:sha(src/n)for n in ns};need(hs==r['source_artifact_hashes']and sha(src/'PRESELECTION-SUPPLY.json')==r['supply_sha256'],'source exact immutable hashes');c=json.load(open(src/'CONTRACT.json'));need(c['source_only']is True and not any(c[k]for k in ('training_authorized','labels_authorized','historical_clearance')),'source scope')
 rows=readj(src/'FROZEN-SOURCE-ROWS.jsonl');need(len(rows)==15000 and C.Counter(z['split']for z in rows)==GOAL and len({z['id']for z in rows})==len({z['canonical_sha256']for z in rows})==15000,'source unique rows');by=C.defaultdict(list);splits={};holdkeys=set();testmeta=[]
 for z in readj(src/'HOLDOUT.jsonl'):
  b=chess.Board();ks=[]
  for i,u in enumerate(z['moves_uci'],1):m=chess.Move.from_uci(u);need(m in b.legal_moves,'holdout illegal');b.push(m);ks.extend([key(b)]if i>=10 else [])
  need(len(ks)==3 and ks==z['suffix_keys']and not holdkeys.intersection(ks),'holdout distinct suffix');holdkeys.update(ks);testmeta.append(dict(id=h(canon(['V3TEST',z['arm'],z['index'],ks[-1]])),game_id='test:'+z['arm']+':'+str(z['index']),canonical_id=ks[-1],state_id=h(canon(z['moves_uci'])),split='test',fresh=True,protected=False,source_scope='V3_NORMAL',source_run=SOURCE,independently_released=False))
 need(len(testmeta)==384 and len(holdkeys)==1152,'holdout total')
 for z in rows:
  need(splits.setdefault(z['index'],z['split'])==z['split'],'source game split');by[z['index']].append(z)
 hists={};seen=set();pcount=0
 for name in sorted(n for n in ns if n.startswith('RAW-')):
  r0=json.load(open(src/name));data=r0['stdout_utf8'].encode();need(h(data)==r0['raw_stdout_sha256'],'source raw content hash')
  for g in map(json.loads,data.splitlines()):
   i=g['index'];need(i not in seen,'source duplicate game index');seen.add(i)
   if i not in by:continue
   b=chess.Board();states={};wanted={z['ply']for z in by[i]};gsha=h(canon(g))
   for ply,u in enumerate(g['moves'],1):
    m=chess.Move.from_uci(u);need(m in b.legal_moves and not b.is_game_over(claim_draw=False),'source illegal complete history');b.push(m);pcount+=1
    if ply>=10:need(key(b)not in holdkeys,'source game overlaps holdout')
    if ply in wanted:states[ply]=(b.fen(en_passant='fen'),key(b),b.is_check(),b.legal_moves.count())
   for z in by[i]:
    hist=g['moves'][:z['ply']];fen,k,check,nlegal=states[z['ply']];need(z['game_sha256']==gsha and z['history_sha256']==h(canon(hist))and z['fen']==fen and z['canonical_sha256']==k and z['id']==h(canon([gsha,z['ply'],k]))and nlegal>0 and not check,'source selected bind');hists[z['id']]=hist
 need(set(hists)=={z['id']for z in rows}and len(seen)==18000,'source full history recovery');need(hs=={n:sha(src/n)for n in ns},'source changed during label audit');return rows,hists,testmeta,hs,c,pcount

def verify(root,terminal,receipt,lease,source_receipt,label_review):
 need(bool(lease)and not receipt.exists(),'exclusive terminal lease/receipt path');p=root/'day25-expansion/agent05-v3';out=root/'day25-expansion/agent05-v3-normal-20k';need(out.is_dir()and not out.is_symlink(),'terminal label directory');rawnames={f'RAW-{b:06d}.json'for b in range(0,15000,BATCH)};meta={'CONTRACT.json','TEST-METADATA.jsonl','DEV-REFERENCE-PLAN.jsonl','LABELS.jsonl','train-000.btd','validation-000.btd','ROW-BINDINGS.jsonl','FULL-HISTORY.jsonl','manifest.json','LABEL-GATE-PRE-ADMISSION.json'};need({f.name for f in out.iterdir()}==rawnames|meta and all(f.is_file()and not f.is_symlink()for f in out.iterdir()),'terminal labels complete exact files');before={f.name:sha(f)for f in out.iterdir()};t=json.load(open(terminal));need(t==dict(schema='AG07_V3_LABEL_TERMINAL_VERIFICATION_LEASE_V1',label_run=RUN,label_gate_sha256=before['LABEL-GATE-PRE-ADMISSION.json'],producer_exit=0,no_active_label_process=True,exclusive_verify_lease=lease),'coordinator terminal receipt mismatch');need(sha(p/'label_v3.py')==DRIVER and all(sha(root/n)==s for n,s in PINS.items()),'label actual pins');s_sha=sha(source_receipt);need(json.load(open(label_review))==dict(schema='AG05_AG07_V3_20K_LABEL_REVIEW_V1',run=RUN,source_receipt_sha256=s_sha,driver_sha256=DRIVER,teacher_nodes=NODES,teacher_gen13_sha256=NET,independent_source_gate_pass=True,labels_only_authorized=True,training_authorized=False),'label review mismatch')
 rows,hists,testmeta,sourcehash,c,pcount=source(root,source_receipt);contract=dict(schema='AG05_V3_20K_LABEL_ONLY_V1',run=RUN,source_receipt_sha256=s_sha,source_artifact_hashes=sourcehash,review_sha256=sha(label_review),driver_sha256=DRIVER,pins=PINS,teacher_nodes=NODES,profile='fresh Gen13 complete legal history Search16 fixed MAX-A2 options',full_replayed_plies=pcount,minimum_admitted={'train':10112,'validation':2500},train_target=12000,dev_target=3000,wdl=255,clip=1000,training_authorized=False,production_approved=False,champion_approved=False,historical_clearance=False,unknown_historical_overlap=c['exclusions']['missing']);need(canon(contract)+b'\n'==(out/'CONTRACT.json').read_bytes()and jl(testmeta)==(out/'TEST-METADATA.jsonl').read_bytes(),'label contract/test metadata exact')
 # Dev reference candidate selection depends solely on frozen source ids, before teacher scores.
 ref=[];rg=set()
 for z in sorted((q for q in rows if q['split']=='validation'),key=lambda q:h(canon(['V3DEV200K',q['id']]))):
  if z['index']in rg:continue
  rg.add(z['index']);ref.append(dict(id=z['id'],game_id=z['game_sha256'],history_sha256=z['history_sha256']))
  if len(ref)==768:break
 need(len(ref)>=512 and jl(ref)==(out/'DEV-REFERENCE-PLAN.jsonl').read_bytes(),'independently frozen dev reference plan')
 cmd=[str(root/'gen17-night/deep_teacher_history'),str(root/'gen17-recovery/gen13-c0.bnn'),str(NODES)];labels=[]
 for b in range(0,len(rows),BATCH):
  subset=list(enumerate(rows[b:b+BATCH],b));inp=''.join(str(i)+' '+' '.join(hists[z['id']])+'\n'for i,z in subset).encode();a=json.load(open(out/f'RAW-{b:06d}.json'));raw=a['stdout_utf8'].encode();err=a['stderr_utf8'].encode();need(a['batch']==b and a['cmd']==cmd and a['input_sha256']==h(inp)and a['raw_sha256']==h(raw)and a['stderr_sha256']==h(err)and a['exit']==0 and len(raw)<=2**20 and len(err)<=65536,'label batch exact raw receipt');labels.extend(label_rows(raw,subset,hists))
  if b%1024==0:print('labels independently replayed',len(labels),flush=True)
 need(len(labels)==15000 and jl(labels)==(out/'LABELS.jsonl').read_bytes(),'independent label summary exact');nodes=sum(z['actual_nodes']for z in labels);need(nodes<=15000*NODES,'node ceiling');ex=C.Counter();records={'train':bytearray(),'validation':bytearray()};bindings=[];history=[];seen=set();games=C.defaultdict(set)
 for q,z in sorted(zip(rows,labels),key=lambda p:p[0]['split']!='validation'):
  need(q['id']==z['id'],'label bind');sp=q['split']
  if z['status']!='accepted':ex[sp+':'+z['status']]+=1;continue
  hist=hists[q['id']];b=board_of(hist);score=max(-1000,min(1000,z['score']));rec=record(b,score,q['index']);k=rec[:24]+rec[27:28]
  if k in seen:ex[sp+':network_duplicate']+=1;continue
  seen.add(k);need(unpack(rec)==(b.piece_map(),score,255,int(not b.turn),q['index']),'independent record roundtrip');records[sp].extend(rec);games[sp].add(q['index']);bindings.append(dict(id=q['id'],game_id=q['game_sha256'],game_index=q['index'],canonical_id=q['canonical_sha256'],state_id=q['history_sha256'],split=sp,source_scope='V3_NORMAL',source_run=SOURCE,independently_released=False,fresh=True,protected=False,actual_nodes=NODES,label_exact=True,teacher_gen13_sha256=NET,record_sha256=h(rec)));history.append(dict(id=q['id'],game_sha256=q['game_sha256'],game_index=q['index'],split=sp,history_moves=hist,true_fen=q['fen'],canonical_sha256=q['canonical_sha256'],history_sha256=q['history_sha256'],raw_cp=z['score'],label_cp=score,actual_nodes=NODES,bestmove=z['bestmove']))
 need(not games['train']&games['validation'],'packed split overlap');packcounts={sp:len(z)//32 for sp,z in records.items()};files=[]
 for sp,z in records.items():
  name=sp+'-000.btd';need(bytes(z)==(out/name).read_bytes(),'actual BTDATA1 byte parity');files.append(dict(file=name,split=sp,rows=packcounts[sp],sha256=before[name]))
 need(jl(bindings+testmeta)==(out/'ROW-BINDINGS.jsonl').read_bytes()and jl(history)==(out/'FULL-HISTORY.jsonl').read_bytes(),'source record bindings/history sidecar parity');manifest=dict(schema=1,format='BTDATA1',record_bytes=32,label_source='own_gen13',dedup='network',rows=packcounts,files=files,research_only=True,production_gate_approved=False,champion_approved=False,source_scope='V3_NORMAL',source_run=SOURCE,teacher_nodes=NODES,teacher_gen13_sha256=NET,wdl_lambda=0,source_contract_sha256=before['CONTRACT.json']);need(canon(manifest)+b'\n'==(out/'manifest.json').read_bytes(),'manifest independent parity');need(sum(packcounts.values())+sum(ex.values())==15000,'label rejection accounting')
 gate=dict(schema='AG05_V3_LABEL_PACK_PRE_ADMISSION_V1',run=RUN,status='LABEL_PACK_REVIEW_PENDING'if packcounts['train']>=10112 and packcounts['validation']>=2500 else 'LABEL_PACK_BLOCK',rows=packcounts,excluded=dict(ex),actual_nodes=nodes,contract_sha256=before['CONTRACT.json'],manifest_sha256=before['manifest.json'],row_bindings_sha256=before['ROW-BINDINGS.jsonl'],full_history_sha256=before['FULL-HISTORY.jsonl'],test_receipt_sha256=before['TEST-METADATA.jsonl'],new_dev_reference_plan_sha256=before['DEV-REFERENCE-PLAN.jsonl'],new_dev_reference_actual_frozen=False,source_receipt_sha256=s_sha,training_authorized=False,protected_test_used=False,production_approved=False,champion_approved=False,global_historical_clearance=False)
 need(canon(gate)+b'\n'==(out/'LABEL-GATE-PRE-ADMISSION.json').read_bytes()and before=={f.name:sha(f)for f in out.iterdir()},'actual gate parity / mutation');result=dict(gate,independent_replay=True,label_artifact_hashes=before,independent_legal_plies=pcount,independent_dev_reference_plan_games=len(ref),independent_packed_unique_keys=len(seen),coordinator_terminal_receipt_sha256=sha(terminal),exclusive_verification_lease=lease,verifier_sha256=sha(Path(__file__)))
 with receipt.open('xb')as f:f.write(canon(result)+b'\n');f.flush();os.fsync(f.fileno())
 print('AG07 independently verified terminal labels',gate['status'],packcounts,nodes,sha(receipt),flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--terminal-receipt',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--lease',required=True);p.add_argument('--source-receipt',type=Path,required=True);p.add_argument('--label-review',type=Path,required=True);a=p.parse_args();verify(a.root.resolve(strict=True),a.terminal_receipt,a.receipt,a.lease,a.source_receipt,a.label_review)
if __name__=='__main__':main()
