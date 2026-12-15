"""Prepare real frozen OHLC and funding for Freqtrade; verify signals before execution."""
import json
from pathlib import Path
import pandas as pd
from freqtrade.data.history.datahandlers.jsondatahandler import JsonDataHandler
from freqtrade.enums import CandleType
from research.macd_lab.lab import PRESETS,signals,validate,stamp,H
from research.macd_lab.freqtrade_adapter.MACDResearch import indicators
ROOT=Path(__file__).resolve().parents[1]
OUT=Path('output/freqtrade')
PAIR='BTC/USDT:USDT'

def main():
    data={k:[] for k in ('trade','mark','funding')}
    for folder in ('extended','data'):
        for p in sorted((ROOT/folder).glob('btcusdt_*.json')):
            for k,v in json.loads(p.read_text()).items(): data[k].extend(v)
    validate(data,stamp('2020-01-01'),stamp('2026-12-01'))
    (OUT/'data'/'futures').mkdir(parents=True,exist_ok=True)
    handler=JsonDataHandler(OUT/'data')
    frames={}
    for label,ct in [('trade',CandleType.FUTURES),('mark',CandleType.MARK)]:
        # Snapshots deliberately retain only OHLC. Volume=1 is an explicit compatibility placeholder.
        # No volume condition or liquidity inference is used.
        df=pd.DataFrame([[r[0],*map(float,r[1:5]),1.0] for r in data[label]],columns=['date','open','high','low','close','volume'])
        df['date']=pd.to_datetime(df.date,unit='ms',utc=True)
        handler.ohlcv_store(PAIR,'4h',df,ct)
        frames[label]=df
    events={}
    for r in data['funding']:
        t=int(r['fundingTime'])//H*H
        if t in events: raise ValueError('duplicate funding bucket')
        events[t]=float(r['fundingRate'])
    funding=pd.DataFrame(list(events.items()),columns=['date','funding_rate'])
    funding['date']=pd.to_datetime(funding.date,unit='ms',utc=True)
    handler.ohlcv_store(PAIR,'4h',funding,CandleType.FUNDING_RATE)
    mask=frames['trade'].date>=pd.Timestamp('2021-01-01',tz='UTC')
    reports=[]
    for name,(w,d,stop) in PRESETS.items():
        reference=signals(data['trade'],w,d)
        df=indicators(frames['trade'],w,d)
        ref=pd.DataFrame(reference,columns=['cross','week'])
        # Indicator timestamps refer to the open of the closed source candle; next-open execution is handled by Freqtrade.
        diff=((df.daily_cross!=ref.cross)|(df.week_state!=ref.week))&mask
        candidate=((df.daily_cross!=0)&(df.daily_cross==df.week_state))&mask
        report={'preset':name,'compared':int(mask.sum()),'mismatches':int(diff.sum()),'entry_candidates':int(candidate.sum()),'volume_placeholder':True}
        print('FREQTRADE_SIGNAL_AUDIT',json.dumps(report),flush=True)
        reports.append(report)
    (OUT/'signal-audit.json').write_text(json.dumps(reports,indent=2))
    if any(r['mismatches'] for r in reports):raise SystemExit('Signal mismatch')
if __name__=='__main__':main()
