"""Read-only BTCUSDT perpetual research. Python 3.10+, standard library."""
import argparse, csv, json, math, time, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

H=14_400_000; DAY=86_400_000
BASE='https://fapi.binance.com'
PRESETS={'A':((12,26,9),(12,26,9),.04),'B':((8,21,5),(9,22,6),.05),'C':((8,21,5),(9,22,6),.03)}
def stamp(s): return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()*1000)
def iso(t): return datetime.fromtimestamp(t/1000,timezone.utc).isoformat()
def get(path, params):
    url=BASE+path+'?'+urllib.parse.urlencode(params)
    for i in range(3):
        try:
            with urllib.request.urlopen(url,timeout=30) as f: obj=json.load(f)
            if not isinstance(obj,list): raise ValueError(str(obj))
            return obj
        except Exception:
            if i==2: raise
            time.sleep(2**i)
def fetch(start,end):
    if start%H or end%H or end<=start or end>int(time.time()*1000)//H*H: raise ValueError('Use aligned UTC dates; end exclusive and closed candles only')
    data={}
    for label,path in [('trade','/fapi/v1/klines'),('mark','/fapi/v1/markPriceKlines')]:
        rows=[]
        for t in range(start,end,1500*H):
            rows+=get(path,dict(symbol='BTCUSDT',interval='4h',startTime=t,endTime=min(end,t+1500*H)-1,limit=1500))
        data[label]=rows
    rows=[]
    for t in range(start,end,250*DAY):
        rows+=get('/fapi/v1/fundingRate',dict(symbol='BTCUSDT',startTime=t,endTime=min(end,t+250*DAY)-1,limit=1000))
    data['funding']=rows
    validate(data,start,end)
    return data

def validate(data,start=None,end=None):
    a=data['trade']; m=data['mark']; f=data['funding']
    if not a or not m: raise ValueError('Empty candle data')
    start=a[0][0] if start is None else start; end=a[-1][0]+H if end is None else end
    expected=list(range(start,end,H))
    for name,rows in [('trade',a),('mark',m)]:
        if [r[0] for r in rows]!=expected: raise ValueError(f'{name}: missing, duplicate or misaligned candles')
        for r in rows:
            o,h,l,c=map(float,r[1:5])
            if not (0<l<=min(o,c)<=max(o,c)<=h and all(map(math.isfinite,(o,h,l,c)))): raise ValueError('Invalid OHLC')
    ft=[int(x['fundingTime']) for x in f]
    if not ft or ft!=sorted(set(ft)) or ft[0]<start or ft[-1]>=end: raise ValueError('Funding coverage/order invalid')
    if ft[0]-start>8*3600000+60000 or end-ft[-1]>8*3600000+60000 or any(y-x>8*3600000+60000 for x,y in zip(ft,ft[1:])): raise ValueError('Funding gap; inspect source before using')
    for row in f:
        if not math.isfinite(float(row['fundingRate'])): raise ValueError('Invalid funding rate')
    return start,end

class MACD:
    def __init__(self,p): self.p=p; self.fast=self.slow=self.signal=None; self.state=0
    def update(self,c):
        a,b,k=self.p
        self.fast=c if self.fast is None else self.fast+(c-self.fast)*2/(a+1)
        self.slow=c if self.slow is None else self.slow+(c-self.slow)*2/(b+1)
        d=self.fast-self.slow
        self.signal=d if self.signal is None else self.signal+(d-self.signal)*2/(k+1)
        s=(d>self.signal)-(d<self.signal); cross=s if s!=self.state else 0; self.state=s
        return cross

def signals(rows,weekly,daily):
    w=MACD(weekly); d=MACD(daily); output=[]
    for r in rows:
        close=int(r[0])+H; cross=0
        if close%DAY==0:
            cross=d.update(float(r[4]))
            if datetime.fromtimestamp(close/1000,timezone.utc).weekday()==0: w.update(float(r[4]))
        output.append((cross,w.state))
    return output

def backtest(data,preset='B',begin='2021-01-01',end=None,capital=10000,margin=.02,fee=.0005,slippage=.0002,stress=False,risk=None):
    start,last=validate(data); b=stamp(begin); e=stamp(end) if end else last
    if not start<b<e<=last or (b-start)<365*DAY or b%H or e%H: raise ValueError('Require at least one year of warm-up, and valid aligned UTC dates')
    if not (capital>0 and 0<margin<=.1 and 0<=fee<.1 and 0<=slippage<.1 and (risk is None or 0<risk<=.01)): raise ValueError('Invalid risk or costs')
    w,d,stop=PRESETS[preset]; a=data['trade']; marks=data['mark']; sig=signals(a,w,d)
    funding=defaultdict(list)
    for x in data['funding']: funding[int(x['fundingTime'])//H*H].append(x)
    eq=capital; peak=capital; dd=0; pos=None; trades=[]; curve=[]; missing=0; fund_total=0; outside=0
    def update(v):
        nonlocal peak,dd
        peak=max(peak,v); dd=max(dd,1-v/peak)
    def mtm(px): return eq+pos['side']*pos['qty']*(px-pos['entry'])-pos['qty']*(px+pos['entry'])*(fee+slippage)
    def settle(ev,mark):
        nonlocal eq,missing,fund_total
        px=float(ev.get('markPrice') or 0)
        if not px: px=mark; missing+=1
        cash=-pos['side']*pos['qty']*px*float(ev['fundingRate']); eq+=cash; pos['funding']+=cash; fund_total+=cash
    def close(px,t,reason):
        nonlocal eq,pos
        pnl=pos['side']*pos['qty']*(px-pos['entry'])-pos['qty']*(px+pos['entry'])*(fee+slippage)+pos['funding']
        eq+=pnl-pos['funding']; trades.append(dict(**pos,exit=px,exit_utc=iso(t),reason=reason,pnl=pnl,equity=eq)); pos=None; update(eq)
    for i,r in enumerate(a):
        t=r[0]
        if t<b or t>=e: continue
        o,h,l,c=map(float,r[1:5]); mo,mh,ml,mc=map(float,marks[i][1:5]); cross,week=sig[i-1]
        evs=funding[t]
        for ev in evs:
            if pos and int(ev['fundingTime'])-t<1000: settle(ev,mo)
        if pos and cross==-pos['side']: close(o,t,'cross')
        if not pos and cross and cross==week and eq>0:
            exposure=min(.5,risk/stop) if risk is not None else margin*5
            pos=dict(side=cross,entry=o,qty=eq*exposure/o,entry_utc=iso(t),funding=0.,base=eq)
        if pos:
            s=pos['side']; sp=pos['entry']*(1-s*stop); hit=ml<=sp if s==1 else mh>=sp
            if hit:
                update(mtm(mo)); px=min(o,sp) if s==1 else max(o,sp)
                if stress: px=l if s==1 else h
                if not l<=px<=h: outside+=1; px=max(l,min(h,px))
                close(px,t,'stop')
            else:
                for ev in evs:
                    if int(ev['fundingTime'])-t>=1000: settle(ev,mo)
                update(mtm(mh if s==1 else ml)); update(mtm(ml if s==1 else mh))
        if pos and t+H==e: close(c,t+H,'end')
        curve.append({'utc':iso(t+H),'equity':mtm(mc) if pos else eq})
    wins=[x['pnl'] for x in trades if x['pnl']>0]; losses=[x['pnl'] for x in trades if x['pnl']<0]
    return dict(preset=preset,begin=begin,end=iso(e),return_pct=100*(eq/capital-1),max_drawdown_pct=100*dd,trades=len(trades),win_pct=100*len(wins)/len(trades) if trades else None,profit_factor=sum(wins)/-sum(losses) if losses else None,worst=min([x['pnl'] for x in trades],default=None),funding_net=fund_total,funding_mark_estimates=missing,stop_proxy_clamps=outside,stress=stress,trade_log=trades,equity_curve=curve)

def write_report(result,path):
    path.mkdir(parents=True,exist_ok=True)
    for key in ('trade_log','equity_curve'):
        rows=result[key]
        with (path/(key+'.csv')).open('w',newline='',encoding='utf-8') as f:
            if rows:
                writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    summary={k:v for k,v in result.items() if k not in ('trade_log','equity_curve')}
    (path/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps(summary,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('download'); q.add_argument('--start',default='2019-09-09'); q.add_argument('--end',default='2026-12-01'); q.add_argument('--output',default='output/macd/data.json')
    q=sub.add_parser('backtest'); q.add_argument('--data',default='output/macd/data.json'); q.add_argument('--preset',choices=PRESETS,default='B'); q.add_argument('--begin',default='2021-01-01'); q.add_argument('--end'); q.add_argument('--capital',type=float,default=10000); q.add_argument('--margin',type=float,default=.02); q.add_argument('--risk',type=float); q.add_argument('--fee',type=float,default=.0005); q.add_argument('--slippage',type=float,default=.0002); q.add_argument('--stress',action='store_true'); q.add_argument('--output',default='output/macd/B')
    args=p.parse_args(); opts=vars(args).copy(); opts.pop('cmd'); output=Path(opts.pop('output'))
    if args.cmd=='download':
        result=fetch(stamp(args.start),stamp(args.end)); output.parent.mkdir(parents=True,exist_ok=True); output.write_text(json.dumps(result,separators=(',',':')),encoding='utf-8'); print({k:len(v) for k,v in result.items()})
    else:
        data=json.loads(Path(opts.pop('data')).read_text(encoding='utf-8')); write_report(backtest(data,**opts),output)
if __name__=='__main__': main()
