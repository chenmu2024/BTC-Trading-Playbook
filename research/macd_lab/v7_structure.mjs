// V7.1 historical research; Node.js standard library, no network.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
function screen(data){
 const H=14400000,D=86400000,ts=s=>Date.parse(s+"T00:00:00Z"),start=ts("2020-01-01"),split=ts("2024-01-01"),end=ts("2026-12-01"),begin=ts("2021-01-01");
 const a=data.trade.map(r=>r.map(Number)),m=data.mark.map(r=>r.map(Number));
 if(a.length!==15156||m.length!==a.length||data.funding.length!==7578)throw Error("coverage");for(let i=0;i<a.length;i++){if(a[i][0]!==start+i*H||m[i][0]!==a[i][0])throw Error("gap");for(const r of [a[i],m[i]])if(!r.slice(1,5).every(Number.isFinite)||!(r[3]>0&&r[3]<=Math.min(r[1],r[4])&&r[2]>=Math.max(r[1],r[4])))throw Error("OHLC")}
 let fund=new Map(),prev=0;for(const r of data.funding){const t=Number(r.fundingTime),b=Math.floor(t/H)*H,rate=Number(r.fundingRate);if(!Number.isFinite(rate)||prev&&(t<=prev||t-prev>28860000))throw Error("funding");prev=t;fund.set(b,[...(fund.get(b)||[]),[t,rate,Number(r.markPrice)||0]])}
 const ema=(x,v,n)=>x===null?v:x+(v-x)*2/(n+1);
 let fast=null,slow=null,sig=null,dh=0,df=null,ds=null,dg=null,dz=0,dailyHist=0,dema=null,dayClose=null,atr=null;
 const features=a.map((r,i)=>{const c=r[4],old=dh;fast=ema(fast,c,12);slow=ema(slow,c,26);const dif=fast-slow;sig=ema(sig,dif,9);dh=Math.sign(dif-sig);atr=atr===null?r[2]-r[3]:(13*atr+Math.max(r[2]-r[3],Math.abs(r[2]-a[i-1][4]),Math.abs(r[3]-a[i-1][4])))/14;
 if((r[0]+H)%D===0){df=ema(df,c,12);ds=ema(ds,c,26);dg=ema(dg,df-ds,9);dz=Math.sign(df-ds);dailyHist=Math.sign(df-ds-dg);dema=ema(dema,c,50);dayClose=c}
 const bounds=n=>{if(i<n)return [Infinity,-Infinity];let old=a.slice(i-n,i);return [Math.max(...old.map(x=>x[2])),Math.min(...old.map(x=>x[3]))]};
 const [hi12,lo12]=bounds(12),[hi24,lo24]=bounds(24),[hi48,lo48]=bounds(48);
 return {hist:dh,cross:dh!==old?dh:0,dz,dailyHist,trend:dayClose===null?0:Math.sign(dayClose-dema),atr,hi12,lo12,hi24,lo24,hi48,lo48,c}
 });
 const rules=[];for(const family of ["breakout","breakout_macd","pullback_macd"])for(const n of (family==="pullback_macd"?[12,24]:[12,24,48]))for(const trend of ["ema50","daily_zero"])for(const side of ["long","short","both"])for(const exit of ["channel","fixed2R"])rules.push({family,n,trend,side,exit});
 function run(c,b,e,{risk=.005,cost=.0007,stress=false,benchmark=false}={}){
 let eq=10000,peak=eq,dd=0,pos=null,trades=[],funding=0,missing=0,clamps=0,held=0,count=0,skippedFunding=0;const update=v=>{peak=Math.max(peak,v);dd=Math.max(dd,1-v/peak)};const mtm=px=>eq+pos.side*pos.qty*(px-pos.entry)-pos.qty*(px+pos.entry)*cost;
 function close(px,t,reason){const pnl=pos.side*pos.qty*(px-pos.entry)-pos.qty*(px+pos.entry)*cost+pos.funding;eq+=pnl-pos.funding;trades.push({side:pos.side,pnl,t,reason,entry:pos.entry,exit:px,qty:pos.qty});pos=null;update(eq)}
 function settle(ev,mo){if(!ev[2])missing++;const cash=-pos.side*pos.qty*(ev[2]||mo)*ev[1];eq+=cash;pos.funding+=cash;funding+=cash}
 for(let i=1;i<a.length;i++){let [t,o,h,l,cl]=a[i];if(t<b||t>=e)continue;let [,mo,mh,ml,mc]=m[i],s=features[i-1],p=features[i-2]||s,trend=c.trend==="ema50"?s.trend:s.dz;
 const evs=fund.get(t)||[];for(const ev of evs)if(pos&&ev[0]-t<1000)settle(ev,mo);
 if(pos&&!benchmark){let side=pos.side,lo=s["lo"+c.n],hi=s["hi"+c.n];if(trend!==side||(c.exit==="channel"&&(side===1?s.c<lo:s.c>hi)))close(o,t,"signal")}
 let dir=0;
 if(benchmark){if(t===b)dir=1}
 else if(c.family==="pullback_macd"){if(s.cross===trend&&trend!==0){const hist=features.slice(Math.max(0,i-1-c.n),i-1);if(hist.some(x=>x.hist===-trend))dir=trend}}
 else{const hi=s["hi"+c.n],lo=s["lo"+c.n];if(trend===1&&s.c>hi&&p.c<=p["hi"+c.n])dir=1;if(trend===-1&&s.c<lo&&p.c>=p["lo"+c.n])dir=-1;if(c.family==="breakout_macd"&&dir!==s.hist)dir=0}
 if(!pos&&dir&&(c.side==="both"||(dir===1&&c.side==="long")||(dir===-1&&c.side==="short"))&&eq>0){const stop=Math.min(.08,Math.max(.02,2*s.atr/o));let exp=benchmark?.1:Math.min(.5,risk/(stop+2*cost));pos={side:dir,entry:o,qty:eq*exp/o,stop,funding:0}}
 count++;if(pos){held++;const side=pos.side,sp=pos.entry*(1-side*pos.stop),tp=pos.entry*(1+side*2*pos.stop);
 const hit=!benchmark&&(side===1?ml<=sp:mh>=sp);const target=!benchmark&&c.exit==="fixed2R"&&(side===1?h>=tp:l<=tp);
 if(hit||target){update(mtm(mo));let px=hit?(stress?(side===1?l:h):(side===1?Math.min(o,sp):Math.max(o,sp))):tp;if(px<l||px>h){clamps++;px=Math.max(l,Math.min(h,px))}skippedFunding+=evs.filter(ev=>ev[0]-t>=1000).length;close(px,t,hit?"stop":"target")}
 else {for(const ev of evs)if(ev[0]-t>=1000)settle(ev,mo);update(mtm(side===1?mh:ml));update(mtm(side===1?ml:mh))}}
 if(pos&&t+H===e)close(cl,t+H,"end")
 }
 const wins=trades.filter(x=>x.pnl>0),losses=trades.filter(x=>x.pnl<0),years=(e-b)/D/365.2425;
 return {n:trades.length,annualTrades:trades.length/years,ret:100*(eq/10000-1),cagr:100*(Math.pow(eq/10000,1/years)-1),dd:dd*100,pf:losses.length?wins.reduce((s,x)=>s+x.pnl,0)/-losses.reduce((s,x)=>s+x.pnl,0):null,win:100*wins.length/Math.max(1,trades.length),long:trades.filter(x=>x.side===1).reduce((s,x)=>s+x.pnl,0),short:trades.filter(x=>x.side===-1).reduce((s,x)=>s+x.pnl,0),funding,hold:100*held/count,missing,clamps,skippedFunding,worst:Math.min(0,...trades.map(x=>x.pnl)),stops:trades.filter(x=>x.reason==="stop").length}
 }
 const rows=rules.map(c=>({c,train:run(c,begin,split)}));const ranked=rows.filter(x=>x.train.annualTrades>=40&&x.train.dd<=15&&x.train.pf>=1.5&&x.train.cagr>=15).sort((a,b)=>b.train.cagr-a.train.cagr);const near=rows.filter(x=>x.train.annualTrades>=40&&x.train.dd<=15&&x.train.pf>=1.05).sort((a,b)=>b.train.cagr-a.train.cagr);
 const selected=ranked.slice(0,5).map(x=>({...x,validation:run(x.c,split,end),stress:run(x.c,split,end,{cost:.0014,stress:true})}));return {count:rows.length,eligible:ranked.length,near:near.length,rows,selected,best:rows.slice().sort((a,b)=>b.train.cagr-a.train.cagr).slice(0,5),nearBest:near.slice(0,5),benchmark:run({side:"long"},begin,split,{benchmark:true}),assumptions:{training:"2021–2023",historicalValidation:"2024–2026-11 (not truly unseen)",risk:.005,cap:.5,cost:.0007,stop:"2ATR bounded 2%–8%",gate:"annual trades >=40, drawdown <=15%, PF>=1.5, CAGR>=15%; only training-selected candidates evaluated on later history",target:"2R or channel exit; stop takes precedence if both touched",market:"historical mark stop, trade OHLC fill proxy; no exact liquidation"}}
}
const root=path.dirname(fileURLToPath(import.meta.url));const data={trade:[],mark:[],funding:[]};for(let y=2020;y<=2026;y++){const d=JSON.parse(fs.readFileSync(path.join(root,y<2023?'extended':'data','btcusdt_'+y+'.json'),'utf8'));for(const k of Object.keys(data))data[k].push(...d[k])}const report=screen(data);const dest=process.argv[2]||'output/macd/v7-structure.json';fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,JSON.stringify(report,null,2));console.log(JSON.stringify({count:report.count,eligible:report.eligible,near:report.near,best:report.best,nearBest:report.nearBest,selected:report.selected},null,2));
