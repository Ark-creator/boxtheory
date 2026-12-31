'use strict';
(() => {
  const el = id => document.getElementById(id);
  const preview = window.BEAR_REPLAY;
  const price = n => n.toFixed(2);
  const cash = n => n.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  const signed = n => (n>0?'+':'')+cash(n);
  const tone = n => n===0?'':n>0?'up':'down';
  const teal='#50d5b6', red='#ff8386', gold='#f2c576', text='#a1b0c6';
  let last = null, chosen = 0, limit = 60, geometry, packet, seenAt, failed = false;
  function notice(title, detail, kind) {
    if (el('state').textContent!==title) el('state').textContent=title;
    el('detail').textContent=detail;
    el('notice').dataset.state=kind;
  }
  function chart() {
    const svg=el('chart');
    svg.replaceChildren();
    geometry=null;
    if(!last) return;
    const width=svg.clientWidth, height=svg.clientHeight;
    if(width<120) return;
    const bars=last.bars.slice(-limit), pos=last.positions[chosen];
    const levels=pos?[[pos.entry,'Entry',gold],[pos.sl,'SL',red],[pos.tp,'TP',teal]].filter(l=>l[0]>0):[];
    const nums=[last.bid,...bars.flatMap(b=>[b[2],b[3]]),...levels.map(l=>l[0])];
    const min=Math.min(...nums),max=Math.max(...nums),pad=Math.max((max-min)*.09,.02);
    const right=width-(width<480?84:102),bottom=height-24,step=right/bars.length;
    const y=n=>bottom-(n-min+pad)/(max-min+2*pad)*bottom;
    const x=i=>(i+.5)*step;
    const add=(tag,attrs,label)=>{
      const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
      Object.entries(attrs).forEach(([k,v])=>node.setAttribute(k,v));
      if(label!==undefined) node.textContent=label;
      svg.append(node);
      return node;
    };
    const line=(x1,y1,x2,y2,color,dash='')=>add('line',{x1,y1,x2,y2,stroke:color,'stroke-dasharray':dash});
    const print=(x,y,s,fill=text,anchor='start')=>add('text',{x,y,fill,'text-anchor':anchor},s);
    for(let k=0;k<5;k++){
      const v=min+(max-min)*k/4;
      line(0,y(v),right,y(v),'#24354a');
      if(!levels.some(l=>Math.abs(y(l[0])-y(v))<22)) print(width-2,y(v)+4,price(v),text,'end');
    }
    const ticks=width<480?3:5;
    for(let k=0;k<ticks;k++){
      const i=Math.round((bars.length-1)*k/(ticks-1));
      line(x(i),0,x(i),bottom,'#1b2c3e');
      print(Math.max(18,Math.min(right-15,x(i))),height-4,bars[i][0].slice(11),text,'middle');
    }
    for(const [i,[,o,h,l,c]] of bars.entries()){
      const color=c>=o?teal:red;
      line(x(i),y(h),x(i),y(l),color);
      add('rect',{x:x(i)-step*.34,y:y(Math.max(o,c)),width:Math.max(1,step*.68),height:Math.max(1,Math.abs(y(o)-y(c))),fill:color});
    }
    // Place nearby price labels on different rows with connectors to the true price.
    const ordered=levels.sort((a,b)=>b[0]-a[0]);
    const rows=[];
    ordered.forEach(([v],i)=>rows.push(Math.max(y(v),(rows[i-1]??-8)+18)));
    for(let i=rows.length-1;i>=0;i--) rows[i]=Math.min(rows[i],(rows[i+1]??bottom+10)-18);
    ordered.forEach(([v,name,color],i)=>{
      line(0,y(v),right,y(v),color,'4 4');
      line(right,y(v),right+5,rows[i],color);
      print(width-2,rows[i]+4,name+' '+price(v),color,'end');
    });
    if(!pos) {
      line(0,y(last.bid),right,y(last.bid),gold,'3 4');
    }
    const cursor=line(0,0,0,bottom,'#c4cfdd','2 4');
    cursor.setAttribute('visibility','hidden');
    geometry={bars,cursor,x,step};
    inspect();
  }
  function inspect(event){
    if(!geometry) return;
    const {bars,cursor,x,step}=geometry;
    const offset=event?event.clientX-el('chart').getBoundingClientRect().left:0;
    const i=event?Math.max(0,Math.min(bars.length-1,Math.floor(offset/step))):bars.length-1;
    cursor.setAttribute('x1',x(i));
    cursor.setAttribute('x2',x(i));
    cursor.setAttribute('visibility',event?'visible':'hidden');
    const [t,o,h,l,c]=bars[i];
    el('ohlc').textContent=t.slice(11)+'   O '+price(o)+'   H '+price(h)+'   L '+price(l)+'   C '+price(c);
  }
  el('chart').onpointermove=inspect;
  el('chart').onpointerdown=inspect;
  el('chart').onpointerleave=()=>inspect();
  new ResizeObserver(chart).observe(el('chart'));
  for(const b of el('ranges').children) b.onclick=()=>{
    limit=Number(b.dataset.n);
    for(const item of el('ranges').children) item.setAttribute('aria-pressed',String(item===b));
    chart();
  };
  function append(parent,tag,txt,cls=''){
    const node=document.createElement(tag);
    node.textContent=txt;
    node.className=cls;
    parent.append(node);
    return node;
  }
  function showLevels(){
    [...el('positions').querySelectorAll('button')].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===chosen)));
    el('legend').replaceChildren();
    append(el('legend'),'span',last.bars.slice(-limit).length+' closed M1 candles');
    append(el('legend'),'span',last.positions.length?'Levels for position '+(chosen+1):'Dashed line shows bid');
    chart();
  }
  function render(s) {
    const before=last?.positions[chosen];
    chosen=Math.max(0,s.positions.findIndex(p=>before&&p.opened===before.opened&&p.entry===before.entry&&p.side===before.side));
    last=s;
    el('empty').hidden=true;
    const pnl=s.positions.reduce((v,p)=>v+p.pnl,0);
    const fmt=v=>cash(v)+' '+s.currency;
    el('time').textContent=s.quoteTime+' · broker';
    el('balance').textContent=fmt(s.balance);
    el('equity').textContent=fmt(s.equity);
    el('pnl').textContent=signed(pnl)+' '+s.currency;
    el('pnl').className=tone(pnl);
    el('count').textContent=String(s.positions.length);
    el('bid').textContent=price(s.bid);
    el('ask').textContent=price(s.ask);
    el('spread').textContent='Spread '+price(s.ask-s.bid);
    el('currency').textContent='P&L in '+s.currency;
    const list=el('positions');
    const focused=list.contains(document.activeElement);
    const scroll=list.scrollTop;
    list.replaceChildren();
    if(!s.positions.length) append(list,'p','No open XAUUSD-STDc positions at this snapshot.');
    const unprotected=s.positions.some(p=>!p.sl);
    el('hint').textContent=unprotected?'A position has no reported stop loss. Verify in MT5.':s.positions.length?'Select a position to see its levels on the chart.':'Balance and equity cover the whole account.';
    el('hint').className=unprotected?'down':'muted';
    s.positions.forEach((p,i)=>{
      const b=append(list,'button','');
      const row=append(b,'span','','row');
      append(row,'span',p.side.toUpperCase()+' · '+p.lots+' lots',p.side==='buy'?'up':'down');
      append(row,'span',signed(p.pnl),tone(p.pnl));
      const fields=append(b,'dl','');
      const values=[['Opened',p.opened.slice(5,16)],['Entry',price(p.entry)],['Stop loss',p.sl?price(p.sl):'None'],['Take profit',p.tp?price(p.tp):'None']];
      if(preview&&p.initialStop!==p.sl) values.push(['Initial stop',price(p.initialStop)]);
      for(const [key,val] of values) {append(fields,'dt',key);append(fields,'dd',val);}
      b.onclick=()=>{chosen=i;showLevels();};
    });
    if(focused) list.children[chosen]?.focus({preventScroll:true});
    list.scrollTop=scroll;
    showLevels();
  }
  if(preview) {
    el('source').textContent='Bear · historical simulation';
    el('foot').textContent='Prices use archived MT5 M1 data. Open P&L and equity estimate liquidation after modeled exit costs. The replay has no connection to a broker.';
    const selector=el('examples');
    selector.hidden=false;
    preview.forEach((item,i)=>selector.add(new Option(item.label,i)));
    selector.onchange=()=>{
      const example=preview[Number(selector.value)];
      notice('Historical example · No live connection',example.detail,'preview');
      last=null;
      render(example.snapshot);
    };
    selector.onchange();
    return;
  }
  function status(){
    const elapsed=(Date.now()-seenAt)/1000;
    const age=packet?.snapshot?Math.max(0,Math.floor(packet.now-packet.receivedAt+elapsed)):null;
    const received=age===null?'No verified update available.':'Last snapshot received '+age+'s ago.';
    if(failed) return notice('Dashboard disconnected',received+' Check the terminal directly.','error');
    if(age===null) return notice('Waiting for the demo terminal','No snapshot is available. Order entry is disabled in this dashboard.','waiting');
    const quoteAge=Math.max(0,Math.floor(packet.now-packet.quoteChangedAt+elapsed));
    if(age>35||packet.now-packet.snapshot.capturedAt+elapsed>50) return notice('Stale demo snapshot',received+' Values below may be out of date.','error');
    if(quoteAge>45) return notice('Demo feed · Quote unchanged',received+' No quote change observed for '+quoteAge+'s. Check the market and terminal.','waiting');
    notice('Demo feed · Receiving snapshots',received+' Broker time is shown below. This does not confirm automation is running.','ok');
  }
  let busy=false;
  async function poll(){
    if(busy) return;
    busy=true;
    try{
      const r=await fetch('/api/snapshot',{cache:'no-store',signal:AbortSignal.timeout(8000)});
      if(!r.ok) throw new Error('Read failed');
      const next=await r.json();
      if(next.snapshot===null&&last){
        // A server restart clears the in-memory sample. Never substitute replay data.
        location.reload();
        return;
      }
      if(next.snapshot&&next.snapshot.mode!=='demo') throw new Error('Unexpected feed');
      if(next.snapshot&&next.snapshot.capturedAt!==last?.capturedAt) render(next.snapshot);
      packet=next;
      seenAt=Date.now();
      failed=false;
    }catch{failed=true;}
    finally{busy=false;status();}
  }
  poll();
  setInterval(poll,5000);
  setInterval(status,1000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden){status();poll();}});
})();
