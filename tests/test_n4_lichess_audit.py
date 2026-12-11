import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n4_lichess_audit import audit

def game(**kw):
    g={'id':'one','status':'outoftime','winner':'white','variant':'standard','rated':True,'createdAt':100,'lastMoveAt':200,'speed':'bullet','clock':{'initial':60,'increment':0},'moves':'e4 e5 Nf3 Nc6','clocks':[5900,5800,5500,10], 'players':{'white':{'user':{'id':'other'},'rating':2500},'black':{'user':{'id':'blackthink'},'rating':2200}}};g.update(kw);return g
class Audit(unittest.TestCase):
    def test_flag_and_black_clock(self):
        r=audit([game()],'Blackthink')['groups'][0];self.assertEqual((r['L'],r['flag_losses']), (1,1));self.assertEqual(r['rows'][0]['last_own_remaining_s'],.1)
    def test_no_flag_win(self):self.assertEqual(audit([game(winner='black')],'Blackthink')['groups'][0]['flag_losses'],0)
    def test_timeout_not_flag(self):
        r=audit([game(status='timeout')],'Blackthink')['groups'][0]
        self.assertEqual((r['flag_losses'],r['timeout_losses'],r['normal_losses']),(0,1,0))
    def test_normal_loss(self):self.assertEqual(audit([game(status='mate')],'Blackthink')['groups'][0]['nonflag_losses'],1)
    def test_distinct_controls(self):self.assertEqual(len(audit([game(),game(id='two',clock={'initial':120,'increment':1})],'Blackthink')['groups']),2)
    def test_skip_live_and_boundary(self):self.assertEqual(audit([game(status='started'),game(id='two',lastMoveAt=500)],'Blackthink',since=0,until=300)['groups'],[])
    def test_missing_clock(self):self.assertFalse(audit([game(clocks=[1])],'Blackthink')['groups'][0]['rows'][0]['clock_coverage'])
    def test_dupes(self):
        with self.assertRaises(ValueError):audit([game(),game()],'Blackthink')
    def test_draw(self):self.assertEqual(audit([game(status='draw',winner=None)],'Blackthink')['groups'][0]['D'],1)
if __name__=='__main__':unittest.main()
