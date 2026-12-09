import unittest,datetime as dt
from report import *
def game(gid,ts,result='1-0',event='Rated Bullet game',variant='Standard',term='Normal',black=False):
    a,b=('other','Blackthink') if black else ('Blackthink','other')
    tags={'Event':event,'Site':'https://lichess.org/'+gid,'White':a,'Black':b,'UTCDate':ts.strftime('%Y.%m.%d'),'UTCTime':ts.strftime('%H:%M:%S'),'Result':result,'WhiteElo':'2300','BlackElo':'2200','Variant':variant,'TimeControl':'120+1','Termination':term}
    return '\n'.join(f'[{k} "{v}"]' for k,v in tags.items())+'\n\n1. e4 '+result+'\n\n'
class Tests(unittest.TestCase):
    def test_cohort(self):
        time=dt.datetime(2026,12,9,10,tzinfo=dt.timezone.utc)
        anchor=game(ANCHOR,time)
        data=game('OLD00001',time-dt.timedelta(seconds=1))+anchor+anchor
        ids={ANCHOR:{'binary_sha256':BINARY,'net_sha256':NETWORK}}
        for i in range(1,100):
            gid=f'N{i:07d}';data+=game(gid,time+dt.timedelta(seconds=i),result='0-1' if i%2 else '1/2-1/2',black=i%2==1)
            ids[gid]={'binary_sha256':BINARY,'net_sha256':NETWORK}
        data+=game('ABORT001',time+dt.timedelta(seconds=101),result='*',term='Aborted')
        data+=game('CASUAL01',time+dt.timedelta(seconds=102),event='Casual Bullet game')
        data+=game('OTHER001',time+dt.timedelta(seconds=103));ids['OTHER001']={'binary_sha256':'different','net_sha256':NETWORK}
        data+=game('UNK00001',time+dt.timedelta(seconds=104),result='0-1',term='Time forfeit')
        a=analyze(records(data),ids,{'id':'blackthink','perfs':{'bullet':{'rating':2345,'prov':True}}})
        self.assertEqual(a['since_switch_total'],101);self.assertEqual(a['verified_total'],100)
        self.assertEqual(a['verified_first_n']['wins'],51);self.assertEqual(a['verified_first_n']['draws'],49)
        self.assertEqual(a['verified_first_n']['by_speed']['bullet']['public_profile_rating'],2345)
        self.assertTrue(a['target_reached_verified'])
        self.assertEqual(a['excluded'],{'older_or_same_second':1,'unrated_or_variant':1,'unfinished_or_aborted':1,'different_engine':1})
        b=analyze(records(data),{});self.assertFalse(b['target_reached_verified']);self.assertEqual(b['verified_total'],0)
    def test_anchor_missing(self):
        with self.assertRaises(ValueError):analyze({}, {})
    def test_time_and_colors(self):
        t=dt.datetime(2026,12,9,10,tzinfo=dt.timezone.utc)
        a=analyze(records(game(ANCHOR,t,result='1-0',black=True,term='Time forfeit')), {})
        self.assertEqual(a['since_switch_first_n']['losses'],1);self.assertEqual(a['since_switch_first_n']['time_losses'],1)
if __name__=='__main__':unittest.main()
