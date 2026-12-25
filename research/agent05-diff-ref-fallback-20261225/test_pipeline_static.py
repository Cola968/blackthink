"""Pure synthetic fixture tests; no project source, labels, or reference panel accessed."""
import datetime as dt
import hashlib
import unittest
import pipeline_common as p
import fresh_reference_source as s
import fresh_reference_labels as l
import chess

def h(x):return hashlib.sha256(str(x).encode()).hexdigest()
class PipelineTests(unittest.TestCase):
 def test_review_schema_exact_and_lease_stage_time(self):
  pins={'driver.py':h('x')};binding={'source':h('s')}
  r=p.review_document('source_plan',pins,binding)
  self.assertEqual(p.validate_review(r,'source_plan',pins,binding),r)
  r['training_authorized']=True
  with self.assertRaises(ValueError):p.validate_review(r,'source_plan',pins,binding)
  now=dt.datetime(2026,12,25,22,0,tzinfo=dt.timezone.utc)
  lease=p.lease_document('source_generate',binding,'DOT-TEST-ONLY',now,now+dt.timedelta(seconds=300))
  p.validate_lease(lease,'source_generate',binding,now)
  with self.assertRaises(ValueError):p.validate_lease(lease,'label_generate',binding,now)
  with self.assertRaises(ValueError):p.validate_lease(lease,'source_generate',binding,now+dt.timedelta(seconds=301))
  with self.assertRaises(ValueError):p.validate_lease(dict(lease,exclusive_heavy=False),'source_generate',binding,now)
 def test_whole_path_coverage_cannot_omit_available_raw(self):
  mandatory={'gen17-night/shard-X/worker0.jsonl','gen17-night/shard-X/jobs.json'}
  coverage=dict(schema='AG07_DIFF_AVAILABLE_RAW_FULLPATH_MEMBERSHIP_V1',agent='AG07',source_run=s.c.RUN,available_scope_complete=True,independent_replay=True,all_legal_prior_raw_paths_covered=True,includes_complete_rejected_censored=True,includes_frozen_jobs=True,global_historical_clearance=False,training_authorized=False,production_approved=False,champion_approved=False,canonical_sha256=h('can'),digest_u64='first 8 SHA256 bytes little-endian',raw_file_hashes={k:h(k)for k in mandatory},membership_arrays=[dict(path='scope/all.u64',sha256=h('array'),rows=5)],replayed_games=3,replayed_plies=100,independent_verifier_sha256=h('v'),exclusive_verification_lease='DOT-AG07-PROOF')
  p.validate_coverage_scope(coverage,mandatory,h('can'))
  bad=dict(coverage,raw_file_hashes={'gen17-night/shard-X/jobs.json':h('j')})
  with self.assertRaises(ValueError):p.validate_coverage_scope(bad,mandatory,h('can'))
  with self.assertRaises(ValueError):p.validate_coverage_scope(dict(coverage,available_scope_complete=False),mandatory,h('can'))
 def test_source_projection_receipt_not_rank(self):
  q={'index':s.c.SEED,'moves':['a2a3']*22,'stats':{'scout_cp':8}}
  # This is projection-only synthetic test; legal replay happens separately before projection.
  row=dict(id=h('r'),index=q['index'],ply=16,phase='opening',stm='white',canonical_sha256=h('can'),history_sha256=p.digest(p.canon(q['moves'][:16])),game_sha256=p.digest(p.canon(q)),fen='synthetic',split='validation')
  row['id']=p.digest(p.canon([row['game_sha256'],row['ply'],row['canonical_sha256']]))
  proj=s.project(row,q)
  self.assertEqual(proj['game_moves_sha256'],p.digest(p.canon(q['moves'])))
  self.assertNotIn('scout_cp',proj)
  with self.assertRaises(ValueError):s.project(dict(row,history_sha256=h('bad')),q)
 def test_immutable_gzip(self):
  rec={'stdin':'x\n','stdout_utf8':'y\n','exit':0};blob=p.encode_raw(rec)
  self.assertEqual(p.decode_raw(blob),rec)
  with self.assertRaises((ValueError,EOFError,OSError)):p.decode_raw(blob+b'x')
 def test_label_parser_exact_order_and_schema(self):
  board=chess.Board();q=[{'id':h('r'),'ordinal':0,'true_fen':board.fen(en_passant='fen')}]
  good=b'position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n0\t20000\t8\ta2a3\t-31\t123\n'
  rows=l.parse_teacher_batch(good,q,20000,chess.Board)
  self.assertEqual(rows[0]['raw_cp'],-31)
  self.assertEqual(rows[0]['id'],q[0]['id'])
  for bad in [good.replace(b'20000',b'20001'),good.replace(b'a2a3',b'a2a5'),good.replace(b'\n0\t',b'\n1\t'),good+b'0\t20000\t8\ta2a3\t0\t1\n',good.replace(b'position',b'id')]:
   with self.assertRaises(ValueError):l.parse_teacher_batch(bad,q,20000,chess.Board)
 def test_common_matrix_keeps_all_three_arms_and_no_static(self):
  q=dict(id=h('r'),ordinal=0,game_id=h('game'),game_index=s.c.SEED,game_moves_sha256=h('moves'),canonical_sha256=h('can'),history_sha256=h('hist'),true_fen=chess.Board().fen(en_passant='fen'),history_moves=['a2a3'])
  tables={n:[dict(id=q['id'],ordinal=0,actual_nodes=n,depth=8,raw_cp=-5,bestmove='a2a3',search_ns=1,legal_move=True)]for n in s.c.BUDGETS}
  out,report=l.common_output([q],tables,minimum=1)
  self.assertEqual(out[0]['raw_cp200'],-5);self.assertNotIn('static_gen13_cp',out[0]);self.assertEqual(report['common_count'],1)
  tables[40000][0]['depth']=1
  out,report=l.common_output([q],tables,minimum=1)
  self.assertEqual(out,[]);self.assertEqual(report['status'],'REFERENCE_LABEL_BLOCK')
  self.assertEqual(report['attempts_by_budget'],{'20000':1,'40000':1,'200000':1})
if __name__=='__main__':unittest.main(verbosity=2)
