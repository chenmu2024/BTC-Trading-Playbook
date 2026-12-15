import json, unittest
from pathlib import Path
from research.macd_lab.lab import backtest, validate, stamp
ROOT=Path(__file__).resolve().parents[1]/'research/macd_lab'
def load_extended():
    data={k:[] for k in ('trade','mark','funding')}
    for folder in ('extended','data'):
        for p in sorted((ROOT/folder).glob('btcusdt_*.json')):
            for k,rows in json.loads(p.read_text()).items():
                data[k].extend(rows)
    return data
class ExtendedMarketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load_extended()
    def test_extended_coverage(self):
        validate(self.data,stamp('2020-01-01'),stamp('2026-12-01'))
        self.assertEqual(len(self.data['trade']),15156)
        self.assertEqual(len(self.data['mark']),15156)
        self.assertEqual(len(self.data['funding']),7578)
    def test_extended_replay(self):
        for preset in 'ABC':
            for stress in (False,True):
                with self.subTest(preset=preset,stress=stress):
                    r=backtest(self.data,preset=preset,begin='2021-01-01',stress=stress)
                    self.assertGreater(r['trades'],0)
                    self.assertAlmostEqual(sum(t['pnl'] for t in r['trade_log']),r['return_pct']*100,places=7)
                    print('MACD_EXTENDED',json.dumps({k:v for k,v in r.items() if k not in ('trade_log','equity_curve')},sort_keys=True),flush=True)
