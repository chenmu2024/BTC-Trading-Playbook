// Frozen market research only. Node.js standard library; no live calls.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
function research(data){
 const H=14400000,D=86400000,ts=s=>Date.parse(s+"T00:00:00Z"),start=ts("2020-01-01"),end=ts("2026-12-01");
 if(data.trade.length!==15156||data.mark.length!==15156||data.funding.length!==7578)throw Error("coverage");
 const a=data.trade.map(r=>r.map(Number)),m=data.mark.map(r=>r.map(Number));for(let i=0;i<a.length;i++){if(a[i][0]!==start+i*H||m[i][0]!==a[i][0])throw Error("gap");for(const r of [a[i],m[i]])if(!r.slice(1,5).every(Number.isFinite)||!(r[3]>0&&r[3]<=Math.min(r[1],r[4])&&r[2]>=Math.max(r[1],r[4])))throw Error("OHLC");}
 const fund=new Map();let prev=0;for(const r of data.funding){let t=Number(r.fundingTime),b=Math.floor(t/H)*H;if(prev&&(t<=prev||t-prev>28860000))throw Error("funding gap");prev=t;const row=[t,Number(r.fundingRate),Number(r.markPrice)||0];if(!Number.isFinite(row[1]))throw Error("funding rate");fund.set(b,[...(fund.get(b)||[]),row]);}
 function macd(p){let f=null,s=null,g=null,state=0;return c=>{f=f===null?c:f+(c-f)*2/(p[0]+1);s=s===null?c:s+(c-s)*2/(p[1]+1);let dif=f-s;g=g===null?dif:g+(dif-g)*2/(p[2]+1);let old=state;state=Math.sign(dif-g);return {h:state,cross:state!==old?state:0,z:Math.sign(dif)};}}
 const series={};for(const [name,p] of [["standard",[12,26,9]],["fast",[9,22,6]]]){const four=macd(p),daily=macd(p);let d={h:0,cross:0,z:0};series[name]=a.map(r=>{let f=four(r[4]);if((r[0]+H)%D===0)d=daily(r[4]);return {f,d:{...d}}})}
 const families=["raw4h","day_hist_cross","day_zero_cross","day_both_cross","day_hist_align","day_hist_hold","day_zero_hold"];
 const candidates=[];for(const p of Object.keys(series))for(const family of families)for(const stop of [.03,.05,.08])candidates.push({p,family,stop});
 function run(c,b,e,risk=.005,cost=.0007,stress=false){let eq=10000,peak=eq,dd=0,pos=null,trades=[],funding=0,exposureSum=0,bars=0,missing=0,clamps=0,skippedFunding=0;let sig=series[c.p];const update=x=>{peak=Math.max(peak,x);dd=Math.max(dd,1-x/peak)};
 function mtm(px){return eq+pos.side*pos.qty*(px-pos.entry)-pos.qty*(px+pos.entry)*cost}
 function close(px,t,reason){let pnl=pos.side*pos.qty*(px-pos.entry)-pos.qty*(px+pos.entry)*cost+pos.funding;eq+=pnl-pos.funding;trades.push({side:pos.side,pnl,reason,t});pos=null;update(eq)}
 function settle(ev,mo){const px=ev[2]||mo;if(!ev[2])missing++;const cash=-pos.side*pos.qty*px*ev[1];eq+=cash;pos.funding+=cash;funding+=cash}
 function direction(s){if(c.family==="raw4h")return s.f.h;if(c.family.includes("zero"))return s.d.z===s.f.h?s.f.h:0;if(c.family.includes("both"))return s.d.h===s.d.z&&s.d.h===s.f.h?s.f.h:0;return s.d.h===s.f.h?s.f.h:0}
 for(let i=1;i<a.length;i++){let [t,o,h,l,cl]=a[i];if(t<b||t>=e)continue;let [,mo,mh,ml,mc]=m[i],s=sig[i-1],prior=sig[i-2]||s,dir=direction(s),prevDir=direction(prior);let evs=fund.get(t)||[];
 for(const ev of evs)if(pos&&ev[0]-t<1000)settle(ev,mo);
 if(pos){let exit=c.family.endsWith("hold")?(c.family.includes("zero")?s.d.z!==pos.side:s.d.h!==pos.side):s.f.h!==pos.side||(c.family!=="raw4h"&&dir!==pos.side);if(exit)close(o,t,"signal")}
 const trigger=c.family==="day_hist_align"?dir!==0&&dir!==prevDir:s.f.cross!==0&&dir===s.f.cross;
 if(!pos&&trigger&&dir&&eq>0){const exposure=Math.min(.5,risk/c.stop);pos={side:dir,entry:o,qty:eq*exposure/o,funding:0}}
 bars++;if(pos){exposureSum++;const sp=pos.entry*(1-pos.side*c.stop),hit=pos.side===1?ml<=sp:mh>=sp;if(hit){update(mtm(mo));let px=stress?(pos.side===1?l:h):(pos.side===1?Math.min(o,sp):Math.max(o,sp));if(px<l||px>h){clamps++;px=Math.max(l,Math.min(h,px))}skippedFunding+=evs.filter(ev=>ev[0]-t>=1000).length;close(px,t,"stop")}else{for(const ev of evs)if(ev[0]-t>=1000)settle(ev,mo);update(mtm(pos.side===1?mh:ml));update(mtm(pos.side===1?ml:mh));}}
 if(pos&&t+H===e)close(cl,t+H,"end")
 }
 let wins=trades.filter(x=>x.pnl>0),losses=trades.filter(x=>x.pnl<0),years=(e-b)/D/365.2425;return {n:trades.length,annualTrades:trades.length/years,ret:100*(eq/10000-1),cagr:100*(Math.pow(eq/10000,1/years)-1),dd:dd*100,pf:losses.length?wins.reduce((s,x)=>s+x.pnl,0)/-losses.reduce((s,x)=>s+x.pnl,0):null,win:100*wins.length/Math.max(1,trades.length),long:trades.filter(x=>x.side===1).reduce((s,x)=>s+x.pnl,0),short:trades.filter(x=>x.side===-1).reduce((s,x)=>s+x.pnl,0),funding,hold:100*exposureSum/bars,missing,clamps,skippedFunding,worst:Math.min(0,...trades.map(x=>x.pnl)),stops:trades.filter(x=>x.reason==="stop").length}
 }
 const trainB=ts("2021-01-01"),split=ts("2024-01-01");const rows=candidates.map(c=>({c,train:run(c,trainB,split)}));const ranked=rows.filter(x=>x.train.annualTrades>=40&&x.train.dd<=15&&x.train.pf>=1.05).sort((a,b)=>b.train.cagr-a.train.cagr);const selected=ranked.slice(0,5).map(x=>({...x,validation:run(x.c,split,end),full:run(x.c,trainB,end),stress:run(x.c,split,end,.005,.0014,true),risk1:run(x.c,split,end,.01),years:Array.from({length:6},(_,i)=>{let y=2021+i;return {y,...run(x.c,ts(y+"-01-01"),Math.min(end,ts((y+1)+"-01-01")))}})}));return {count:rows.length,eligible:ranked.length,rows,selected,bestRegardless:[...rows].sort((a,b)=>b.train.cagr-a.train.cagr).slice(0,5),period:{train:"2021–2023",validation:"2024–2026-11"},assumptions:{risk:.005,cost:.0007,stressCost:.0014,cap:.5,selection:"training only: annual trades >=40, DD<=15%, PF>=1.05; top 5 CAGR",historicalNotUnseen:true}}
}
const root=path.dirname(fileURLToPath(import.meta.url));const data={trade:[],mark:[],funding:[]};for(let y=2020;y<=2026;y++){const d=JSON.parse(fs.readFileSync(path.join(root,y<2023?'extended':'data','btcusdt_'+y+'.json'),'utf8'));for(const k of Object.keys(data))data[k].push(...d[k])}const report=research(data);const dest=process.argv[2]||'output/macd/v7-screen.json';fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,JSON.stringify(report,null,2));console.log(JSON.stringify({count:report.count,eligible:report.eligible,selected:report.selected},null,2));
