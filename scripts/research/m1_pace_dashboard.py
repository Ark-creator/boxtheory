"""Build the offline comparison of short-period MT5 outcomes from summary.csv."""
import csv
import json
import math
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "docs/research/m1-pace-mt5-2026-12-27"
CODES = ("S06", *(f"P{i:02}" for i in range(1, 13)))
FIELDS = "base_net dd_pct trades stress_net stress_dd late_net quote_net fills recheck_net".split()
PERIODS = [f"{phase}_{n}" for phase in ("early", "late", "all") for n in (5, 10, 20)]


def render(summary):
    data = {}
    counts = {}
    for row in summary:
        code = row["code"]
        if code in data or code not in CODES:
            raise ValueError(f"Duplicate or unknown strategy {code}")
        values = {k: float(row[k]) for k in FIELDS}
        flags = {k: str(row[k]).lower() for k in ("selected", "passed")}
        if not all(map(math.isfinite, values.values())) or not set(flags.values()) <= {"true", "false"}:
            raise ValueError(f"Invalid summary for {code}")
        windows = {}
        for period in PERIODS:
            m, p, n, w = (float(row[f"{period}_{k}"]) for k in ("median", "positive", "total", "worst"))
            if (not all(map(math.isfinite, (m, p, n, w))) or w > m or not 0 <= p <= n
                    or not p.is_integer() or not n.is_integer() or n < 1 or counts.setdefault(period, n) != n):
                raise ValueError(f"Invalid or unmatched windows for {code} in {period}")
            windows[period] = dict(median=m, positive=int(p), total=int(n), worst=w)
        data[code] = dict(code=code, description=row["description"], windows=windows,
                          **values, **{k: v == "true" for k, v in flags.items()})
    if set(data) != set(CODES):
        raise ValueError(f"Missing strategies {sorted(set(CODES) - set(data))}")
    packed = json.dumps([data[k] for k in CODES], ensure_ascii=False, separators=(",", ":"))
    return PAGE.replace("__RECORDS__", packed.replace("<", r"\u003c"))


def build():
    with (DOC / "summary.csv").open(encoding="utf-8-sig", newline="") as stream:
        page = render(csv.DictReader(stream))
    (DOC / "index.html").write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GoldLogic · Short-term profit and consistency</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#163235;background:#f3f5f1;font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1260px;margin:auto;padding:24px}
header,nav,.line,.controls,.group,.legend,label{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header,.line,.controls{justify-content:space-between}
header{font-size:13px;font-weight:650}
header strong{font-size:12px;letter-spacing:.08em}
header strong:before{content:"";display:inline-block;width:8px;height:13px;background:#ae7416;transform:skewX(-14deg);margin-right:9px;vertical-align:-2px}
a{color:#12615e;text-underline-offset:3px}
h1{font-size:clamp(26px,4vw,38px);letter-spacing:-.04em;line-height:1.13;margin:18px 0 6px}
h2{font-size:18px;letter-spacing:-.02em;margin:0}
p{margin:6px 0;color:#445e60}
.alert{font-size:14px;color:#704816;border-left:3px solid #bd8734;padding-left:10px}
button,select{cursor:pointer;color:inherit;font:inherit}
button{border:0;background:transparent}
button:focus-visible,select:focus-visible,.scroll:focus-visible,a:focus-visible{outline:3px solid #c88b23;outline-offset:-2px}
.controls{margin:16px 0 10px}
.group{background:#e1e8e4;border-radius:11px;gap:2px;padding:4px}
.group button{font-size:14px;font-weight:600;padding:7px 13px;border-radius:8px}
.group button:hover{background:white}
.group button[aria-pressed=true]{color:white;background:#173e40}
section{border:1px solid #d7e0dc;border-radius:15px;background:white;overflow:hidden;margin-bottom:14px}
.chart{display:grid;grid-template-columns:minmax(0,1fr) 303px;gap:12px;padding:14px}
.plot{min-width:0}
.plot .line{padding:2px 8px}
.legend,.note,footer,#count{font-size:13px;color:#475e60}
.legend{margin:3px 7px 0;gap:12px}
.legend i{display:inline-block;width:10px;height:10px;vertical-align:0;margin-right:5px}
.ref{background:#875611;transform:rotate(45deg)}
.region{background:#d7f1e6;border:1px solid #73ae99}
.chosen{border:2px solid #674b9c;border-radius:50%}
.scroll{overflow:auto}
svg{display:block;width:100%;min-width:590px;font-size:12px}
svg text{fill:#425f61}
svg .axis{font-size:13px;font-weight:600;fill:#153e40}
svg .point{cursor:pointer;outline:none}
.point:hover rect,.point:focus-visible rect{stroke:#132f32;stroke-width:2}
.point .label{font-size:12px;font-weight:650;fill:#145b50}
.point .active{fill:white}
.point .pick{fill:#664994}
.point .base{fill:#754c0f}
aside{border-radius:12px;background:#153e40;color:white;padding:15px 17px;min-width:0}
label{font-size:14px;font-weight:600;gap:8px}
select{background:white;color:#173f40;border:0;border-radius:6px;font-size:15px;font-weight:650;padding:4px 8px}
#flag{font-size:12px;color:#ffdc9a}
#detail{font-size:13px;color:#e3eeec}
.metric{margin-top:11px;border-top:1px solid #ffffff33;padding-top:8px}
.metric b{font-size:23px;display:block;letter-spacing:-.02em}
aside small,aside dt{color:#cee1df;font-size:12px}
aside dl{display:grid;grid-template-columns:1fr auto;gap:5px 8px;align-items:center;font-size:13px;margin:14px 0 0}
aside dd{margin:0;text-align:right;font-weight:650}
#same{color:#ffdc9a;font-size:12px;margin-top:12px}
.intro{padding:13px 16px 9px}
.intro p{font-size:14px;margin-bottom:0}
table{border-spacing:0;width:100%;min-width:1030px;font-size:14px}
td,th{border-bottom:1px solid #e4eae6;text-align:right;vertical-align:middle;padding:8px;white-space:nowrap}
thead th{background:#ecf2ef;font-size:12px;padding:0}
thead button{font-weight:650;padding:10px 8px;width:100%;text-align:inherit}
thead th[aria-sort]:not([aria-sort=none]),thead button:hover{background:#d3e9e1;color:#0a5247}
th:first-child{position:sticky;left:0;box-shadow:1px 0 #e3ebe7;white-space:normal;text-align:left;width:22%;min-width:211px}
tbody th{font-size:13px;font-weight:400;background:white}
tbody tr:hover>*,tr.focus>*{background:#eff7f4}
tr.focus th{box-shadow:inset 4px 0 #0c7b69}
tbody tr:first-child>*{border-bottom:2px solid #b8cfc9}
td:last-child,thead th:last-child button{padding-right:15px}
.inspect{display:flex;gap:7px;align-items:center;width:100%;text-align:left;padding:1px}
.inspect b{background:#e1f0e9;color:#0d584a;min-width:42px;padding:4px;text-align:center;border-radius:5px}
.inspect small{display:block;color:#664994;font-weight:650}
tbody tr:first-child .inspect b{background:#faedd0;color:#754c0f}
.loss{color:#9c342e}.gain{color:#00614f}
.note{padding:10px 16px;margin:0;background:#fafbf9}
.chart+.note{padding:10px 16px}
@media(max-width:940px){
.chart{grid-template-columns:1fr}
aside{display:grid;grid-template-columns:1fr 1fr;gap:8px 18px}
aside dl{margin:0}.metric{margin:0}#same{margin:0}
}
@media(max-width:700px){
main{padding:16px 9px}.line,.controls{gap:8px}
.group button{font-size:13px;padding:7px 9px}.chart{padding:10px 6px}
aside{padding:12px}aside>div:first-child,aside dl,#same{grid-column:1/-1}
.legend{gap:8px;font-size:12px}.intro{padding:11px}
th:first-child{min-width:145px;width:15%}.inspect{display:block;font-size:12px}
.inspect b{display:inline-block;min-width:0;padding:2px 4px;margin-right:4px}
th,td,thead button{padding:7px}
}
</style></head>
<body><main>
<header><strong>GOLDLOGIC &nbsp; / &nbsp; MT5 &nbsp; / &nbsp; XAUUSD-STDc &nbsp; / &nbsp; M1</strong>
<nav><a href="REPORT.md">Study report</a><a href="PLAN.md">Test plan</a><a href="summary.csv">Results CSV</a></nav></header>
<h1>Which rules improved both profit and consistency?</h1>
<p>12 variations against S06 · $1,000 per restart · 1:500 modeled leverage · 231 sessions from February 2 to December 22, 2026</p>
<p class="alert">These overlapping windows reuse historical prices. Even the later dates have been studied before. Results are exploratory and provide no independent holdout.</p>
<noscript>Open the results CSV above or enable JavaScript to compare the strategies.</noscript>
<div class="controls">
<div class="group" role="group" aria-label="Sessions per restart">
<button data-n="5">5 sessions</button><button data-n="10">10 sessions</button><button data-n="20">20 sessions</button>
</div>
<div class="group" role="group" aria-label="Broker dates">
<button data-phase="early">Feb–Jun</button><button data-phase="late">Jul–Dec</button><button data-phase="all">All dates</button>
</div>
</div>
<section>
<div class="chart">
<div class="plot">
<div class="line"><h2 id="title"></h2><span id="count" aria-live="polite"></span></div>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable scatterplot"><svg id="scatter" viewBox="0 0 770 402" role="group" aria-label="Profitable share against median net profit"></svg></div>
<div class="legend"><span><i class="ref"></i>S06 reference</span><span><i class="chosen"></i>Study selection</span><span><i class="region"></i>Higher on both measures</span></div>
</div>
<aside aria-live="polite">
<div><label>Inspect <select id="code"></select><span id="flag"></span></label><p id="detail"></p></div>
<div class="metric"><small>Profitable windows</small><b id="share"></b><small id="shareDelta"></small></div>
<div class="metric"><small>Median net per restart</small><b id="median"></b><small id="medianDelta"></small></div>
<dl id="facts"></dl><div id="same"></div>
</aside>
</div>
<p class="note">Each point uses all complete starts in the chosen period. Farther right means more profitable starts. Higher means more median profit. Dashed lines cross at S06. Labels may move for readability. A plus sign on a label indicates shared coordinates. Select it again to cycle through those rules.</p>
</section>
<section>
<div class="intro"><h2>Short restarts and continuous trading</h2>
<p id="explain"></p></div>
<div class="scroll" tabindex="0" role="region" aria-label="Sortable results">
<table aria-label="Strategy comparison"><thead id="head"></thead><tbody id="body"></tbody></table>
</div>
<p class="note">Select any heading to sort. S06 remains first. Select a strategy to inspect it above. Max DD is the largest peak-to-trough equity decline. Stress doubles slippage and fees. The full account carries its loss history across sessions.</p>
</section>
<footer>
<p>Quote net and fills cover only 15 recorded MT5 sessions from December 4 to 24, 2026. Each order has a simulated 150 ms price check and 250 ms transmission. Recheck adds 150 ms for refreshed requests.</p>
<p>All dollar figures are USD after modeled costs. A profitable restart ends above $1,000. Observed shares are descriptive. They cannot establish the probability of future gains.</p>
</footer>
</main>
<script>
const rows=__RECORDS__, el=id=>document.getElementById(id), select=el('code');
const lengths=[...document.querySelectorAll('[data-n]')], phases=[...document.querySelectorAll('[data-phase]')];
const dates={early:'Feb 2–Jun 30',late:'Jul 1–Dec 22',all:'Feb 2–Dec 22'};
const labels={code:'Strategy',share:'Profitable',median:'Median',worst:'Worst',base_net:'Full net',dd_pct:'Max DD',trades:'Trades',stress_net:'Stress net',stress_dd:'Stress DD',quote_net:'Quote net',fills:'Fills',recheck_net:'Recheck'};
const dollars=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const usd=n=>dollars.format(n),pct=n=>n.toFixed(2)+'%',sign=n=>n>0?'+':n<0?'−':'';
const safe=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
let period='late',n=5,sort='code',asc=true;
const sample=r=>r.windows[period+'_'+n], share=h=>100*h.positive/h.total;
function profile(){
 const r=rows.find(a=>a.code===select.value), ref=sample(rows[0]),h=sample(r);
 const dx=share(h)-share(ref),dy=h.median-ref.median;
 el('detail').textContent=r.description;
 el('flag').textContent=r.selected?'Study selection':r.code==='S06'?'Reference':'';
 el('share').textContent=pct(share(h));
 el('shareDelta').textContent=sign(dx)+Math.abs(dx).toFixed(2)+' percentage points vs S06';
 el('median').textContent=usd(h.median);
 el('medianDelta').textContent=sign(dy)+usd(Math.abs(dy))+' vs S06';
 const facts=[['Profitable starts',h.positive+' / '+h.total],['Worst restart',usd(h.worst)],['Full-run net',usd(r.base_net)],
  ['Max equity drawdown',pct(r.dd_pct)],['July restart net',usd(r.late_net)],['15-session quote net',usd(r.quote_net)],['Passed study checks',r.passed?'Yes':'No']];
 el('facts').innerHTML=facts.map(([a,b])=>'<dt>'+a+'</dt><dd>'+b+'</dd>').join('');
 const matches=rows.filter(a=>a!==r&&sample(a).median===h.median&&share(sample(a))===share(h));
 el('same').textContent=matches.length?'Same point as '+matches.map(a=>a.code).join(', '):'';
}
function axis(values,isPercent){
 let a=Math.min(...values),b=Math.max(...values);
 const spread=Math.max(b-a,isPercent?1:.25);
 a-=spread*.15;b+=spread*.15;
 const raw=(b-a)/6,unit=10**Math.floor(Math.log10(raw));
 const step=unit*[1,2,2.5,5,10].find(x=>x>=raw/unit);
 a=Math.floor(a/step)*step;b=Math.ceil(b/step)*step;
 if(isPercent){a=Math.max(0,a);b=Math.min(100,b);}
 const ticks=[];
 for(let i=0;a+i*step<=b+step*1e-8;i++)ticks.push(+(a+i*step).toFixed(8));
 const digits=step>=1&&Number.isInteger(step)?0:Math.max(1,-Math.floor(Math.log10(step)))+Number(!Number.isInteger(step*10));
 return {ticks,digits,scale:v=>(v-a)/(b-a)};
}
function scatter(){
 const X=axis(rows.map(r=>share(sample(r))),true),Y=axis(rows.map(r=>sample(r).median),false);
 const x=v=>86+658*X.scale(v),y=v=>352-326*Y.scale(v);
 const ref=sample(rows[0]),rx=x(share(ref)),ry=y(ref.median);
 const ahead=rows.filter(r=>sample(r).positive>ref.positive&&sample(r).median>ref.median).length;
 el('title').textContent=dates[period]+' · '+ref.total+' starts of '+n+' sessions';
 el('count').textContent=ahead+' of 12 improved both measures';
 let grid='<rect x="'+rx+'" y="26" width="'+(744-rx)+'" height="'+(ry-26)+'" fill="#e2f5eb"/>';
 for(const v of X.ticks){
  const a=x(v);
  grid+='<path d="M'+a+' 26V352" stroke="#dbe5df"/><text x="'+a+'" y="370" text-anchor="middle">'+v.toFixed(X.digits)+'%</text>';
 }
 for(const v of Y.ticks){
  const a=y(v);
  grid+='<path d="M86 '+a+'H744" stroke="#dbe5df"/><text x="76" y="'+(a+4)+'" text-anchor="end">'+sign(Math.min(0,v))+'$'+Math.abs(v).toFixed(Y.digits)+'</text>';
 }
 grid+='<path d="M'+rx+' 26V352M86 '+ry+'H744" fill="none" stroke="#9a6b21" stroke-width="1.4" stroke-dasharray="5 4"/>';
 grid+='<text x="86" y="15" class="axis">Median net profit (USD)</text><text x="415" y="395" text-anchor="middle" class="axis">Share of profitable restarts</text>';
 // Only the text moves. Exact ties use one marker with a selector for every member.
 const grouped=new Map();
 for(const r of rows){
  const h=sample(r),k=h.positive+'/'+h.total+'|'+h.median;
  if(!grouped.has(k))grouped.set(k,{x:x(share(h)),y:y(h.median),members:[]});
  grouped.get(k).members.push(r);
 }
 const pts=[...grouped.values()],boxes=[];
 let leaders='',marks='',captions='';
 for(const p of pts){
  const ids=p.members.map(r=>r.code),active=ids.includes(select.value),base=ids.includes('S06'),picked=p.members.some(r=>r.selected);
  const label=(active?select.value:ids[0])+(ids.length>1?' +'+(ids.length-1):'');
  const w=ids.length>1?65:39,h=20;
  let best=null;
  // Search nearest free rectangles, excluding all point centers and earlier labels.
  for(let a=85;a+w<=750;a+=6)for(let b=20;b+h<=355;b+=5){
   const d=(a+w/2-p.x)**2+(b+h/2-p.y)**2;
   if(best&&d>=best.d)continue;
   if(pts.some(q=>q.x>a-10&&q.x<a+w+10&&q.y>b-10&&q.y<b+h+10))continue;
   if(boxes.some(q=>a<q.a+q.w+2&&a+w+2>q.a&&b<q.b+h+2&&b+h+2>q.b))continue;
   best={a,b,d,w};
  }
  boxes.push(best);
  const {a,b}=best,cx=a+w/2,cy=b+h/2;
  const color=base?'#895811':'#0a7b69', text=active?'active':base?'base':picked?'pick':'';
  leaders+='<path d="M'+p.x+' '+p.y+'L'+cx+' '+cy+'" stroke="#829d94" fill="none"/>';
  const h0=sample(p.members[0]),hint=ids.join(', ')+' · '+pct(share(h0))+' · '+usd(h0.median);
  const tag=' data-ids="'+ids.join(',')+'"';
  const shape=base?'<path d="M0 -6L6 0L0 6L-6 0Z"/>':'<circle r="5"/>';
  marks+='<g transform="translate('+p.x+' '+p.y+')"'+tag+' style="cursor:pointer"><title>'+hint+'</title>'+
   (picked?'<circle r="8" fill="none" stroke="#674b9c" stroke-width="2"/>':'')+
   '<g fill="'+color+'" stroke="white" stroke-width="1.3">'+shape+'</g></g>';
  captions+='<g class="point" role="button" tabindex="0" aria-label="'+hint+'" aria-pressed="'+active+'"'+tag+'><title>'+hint+'</title>'+
   '<rect x="'+a+'" y="'+b+'" width="'+w+'" height="20" rx="5" fill="'+(active?'#143f41':base?'#fff0d6':picked?'#efe8fc':'#eef6f2')+'"/>'+
   '<text x="'+cx+'" y="'+(cy+4)+'" class="label '+text+'" text-anchor="middle">'+label+'</text></g>';
 }
 el('scatter').innerHTML=grid+leaders+marks+captions;
}
function get(r,k){
 if(k==='code')return rows.indexOf(r);
 if(k==='share')return share(sample(r));
 return sample(r)[k]??r[k];
}
function table(){
 const keys=Object.keys(labels);
 el('explain').textContent='Profitable share, median and worst net use '+n+'-session restarts from '+dates[period]+'. Full-run figures use all 231 sessions. Quote results cover 15 sessions.';
 el('head').innerHTML='<tr>'+keys.map(k=>{
  const active=k===sort,aria=active?(asc?'ascending':'descending'):'none';
  return '<th scope="col" aria-sort="'+aria+'"><button data-sort="'+k+'">'+labels[k]+(active?(asc?' ↑':' ↓'):' ↕')+'</button></th>';
 }).join('')+'</tr>';
 function cell(r,k){
  const v=get(r,k);
  if(k==='trades'||k==='fills')return '<td>'+v+'</td>';
  if(k==='share'||k==='dd_pct'||k==='stress_dd')return '<td>'+pct(v)+'</td>';
  return '<td class="'+(v<0?'loss':v>0?'gain':'')+'">'+usd(v)+'</td>';
 }
 const ordered=rows.slice(1).sort((a,b)=>(asc?1:-1)*(get(a,sort)-get(b,sort)));
 el('body').innerHTML=[rows[0],...ordered].map(r=>{
  const on=select.value===r.code;
  return '<tr class="'+(on?'focus':'')+'"><th scope="row"><button class="inspect" data-code="'+r.code+'" aria-pressed="'+on+'"><b>'+r.code+'</b><span>'+safe(r.description)+(r.selected?'<small>Study selection</small>':'')+'</span></button></th>'+keys.slice(1).map(k=>cell(r,k)).join('')+'</tr>';
 }).join('');
}
function draw(){
 lengths.forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.n===n)));
 phases.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.phase===period)));
 scatter();profile();table();
}
select.innerHTML=rows.map(r=>'<option>'+r.code+'</option>').join('');
select.value=(rows.find(r=>r.selected)||rows[0]).code;
select.addEventListener('change',draw);
lengths.forEach(b=>b.addEventListener('click',()=>{n=+b.dataset.n;draw();}));
phases.forEach(b=>b.addEventListener('click',()=>{period=b.dataset.phase;draw();}));
function activate(event){
 const point=event.target.closest('[data-ids]');
 if(!point)return;
 const ids=point.dataset.ids.split(',');
 select.value=ids[(ids.indexOf(select.value)+1)%ids.length];draw();
 if(event.type==='keydown')el('scatter').querySelector('g.point[data-ids="'+ids.join(',')+'"]').focus({preventScroll:true});
}
el('scatter').addEventListener('click',activate);
el('scatter').addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();activate(e);}});
el('head').addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button)return;
 const k=button.dataset.sort;
 asc=sort===k?!asc:['code','dd_pct','stress_dd'].includes(k);
 sort=k;table();el('head').querySelector('[data-sort="'+k+'"]').focus({preventScroll:true});
});
el('body').addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button)return;
 select.value=button.dataset.code;draw();select.focus({preventScroll:true});select.scrollIntoView({block:'center'});
});
draw();
</script></body></html>"""


if __name__ == "__main__":
    build()
