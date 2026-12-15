import unittest, math
from research.macd_lab.lab import H, stamp, MACD, signals, validate, backtest
class Tests(unittest.TestCase):
    def make(self):
        start=stamp('2019-01-01'); n=6*730
        a=[]; m=[]; f=[]
        for i in range(n):
            p=10000+2000*math.sin(i/65)+500*math.sin(i/7); t=start+i*H
            r=[t,p,p*1.02,p*.98,p,0,t+H-1]; a.append(r); m.append(r.copy())
            if i%2==0: f.append({'fundingTime':t,'fundingRate':'0.0001','markPrice':str(p)})
        return {'trade':a,'mark':m,'funding':f}
    def test_macd_constant(self):
        m=MACD((12,26,9)); self.assertEqual([m.update(100) for _ in range(50)],[0]*50)
    def test_no_lookahead(self):
        a=self.make()['trade']; x=signals(a,(12,26,9),(12,26,9)); self.assertEqual(x[:1000],signals(a[:1000],(12,26,9),(12,26,9)))
    def test_missing_candle(self):
        d=self.make(); d['mark'].pop(10)
        with self.assertRaises(ValueError): validate(d)
    def test_missing_funding(self):
        d=self.make(); d['funding'].pop(10)
        with self.assertRaises(ValueError): validate(d)
    def test_warmup(self):
        with self.assertRaises(ValueError): backtest(self.make(),begin='2019-06-01')
    def test_account_reconciliation(self):
        r=backtest(self.make(),begin='2020-02-01'); self.assertGreater(r['trades'],0); self.assertAlmostEqual(sum(x['pnl'] for x in r['trade_log']),r['return_pct']*100,places=7)
    def test_higher_cost(self):
        d=self.make(); a=backtest(d,begin='2020-02-01'); b=backtest(d,begin='2020-02-01',fee=.0025); self.assertLessEqual(b['return_pct'],a['return_pct'])
    def test_stress(self):
        d=self.make(); a=backtest(d,begin='2020-02-01'); b=backtest(d,begin='2020-02-01',stress=True); self.assertLessEqual(b['return_pct'],a['return_pct'])
    def test_unaligned_date(self):
        with self.assertRaises(ValueError): backtest(self.make(),begin='2020-02-01T01:00:00')
if __name__=='__main__': unittest.main()
