import json, unittest
from pathlib import Path
from research.macd_lab.lab import backtest, validate
class FrozenMarketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {k: [] for k in ('trade','mark','funding')}
        for path in sorted(Path('research/macd_lab/data').glob('btcusdt_*.json')):
            for key, rows in json.loads(path.read_text()).items():
                cls.data[key].extend(rows)
    def test_real_snapshot(self):
        validate(self.data)
        self.assertEqual(len(self.data['trade']), 8580)
        self.assertEqual(len(self.data['mark']), 8580)
        self.assertEqual(len(self.data['funding']), 4290)
    def test_real_replay(self):
        for preset in 'ABC':
            with self.subTest(preset=preset):
                r = backtest(self.data,preset=preset,begin='2024-01-01')
                self.assertGreater(r['trades'],0)
                self.assertAlmostEqual(sum(x['pnl'] for x in r['trade_log']),r['return_pct']*100,places=7)
                print('MACD_REAL_REPLAY',json.dumps({k:v for k,v in r.items() if k not in ('trade_log','equity_curve')},sort_keys=True),flush=True)
    def test_real_stress(self):
        for preset in 'ABC':
            with self.subTest(preset=preset):
                r=backtest(self.data,preset=preset,begin='2024-01-01',stress=True)
                self.assertGreater(r['trades'],0)
                self.assertAlmostEqual(sum(x['pnl'] for x in r['trade_log']),r['return_pct']*100,places=7)
                print('MACD_REAL_STRESS',json.dumps({k:v for k,v in r.items() if k not in ('trade_log','equity_curve')},sort_keys=True),flush=True)
