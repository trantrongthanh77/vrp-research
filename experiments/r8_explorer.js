const archive=/*MAP*/{}, base=/*BASE*/[]
const canvas=$('geo'), colors=['#006f68','#9838ae']
const towns=['Mỹ Tho','Tân An','Cần Thơ','Biên Hòa','Long Khánh','TP.HCM']
const FLEET_PALETTE = [
  '#0b7285', '#c92a2a', '#2b8a3e', '#d9480f',
  '#5f3dc4', '#a61e4d', '#1864ab', '#5c940d',
  '#862e9c', '#e67700', '#087f5b', '#364fc7',
];

const routeColor = i =>
  i < FLEET_PALETTE.length
    ? FLEET_PALETTE[i]
    : `hsl(${Math.round((i * 137.508) % 360)} 64% 38%)`;

/**
 * Draw all routes on canvas with distinct colors, faded background in detail mode,
 * viewport/pixel culling for smooth zoom, and Path2D hit targets for clicking.
 * Uses existing globals: legs, archive.paths, X, Y, w, h.
 *
 * @param {CanvasRenderingContext2D} ctx
 * @param {number[][]} routes - Array of routes (each a sequence of point IDs)
 * @param {number} [chosen=-1] - Selected route index, or -1 for fleet overview
 * @param {string|number} [side='A'] - Map panel identifier ('A'/'B' or 0/1)
 * @returns {{routeIndex:number, side:string|number, color:string, path:Path2D, hitWidth:number}[]}
 */
function fleetLayer(ctx, routes, chosen = -1, side = 'A') {
  if (!routes || !routes.length) return [];
  const overview = chosen < 0 || chosen >= routes.length;
  const pad = 16;
  const minStepPx = 1.2;
  const targets = [];

  // Build screen-space Path2D per route with bbox culling & vertex decimation.
  const buildRoutePath = r => {
    const path = new Path2D();
    let hasSeg = false;
    for (const leg of visibleLegs(r)) {
      const p = archive.paths[leg[0]];
      if (!p || p.length < 4) continue;
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (let k = 0; k < p.length; k += 2) {
        const sx = X(p[k]), sy = Y(p[k + 1]);
        if (sx < minX) minX = sx;
        if (sx > maxX) maxX = sx;
        if (sy < minY) minY = sy;
        if (sy > maxY) maxY = sy;
      }
      if (maxX < -pad || minX > w + pad || maxY < -pad || minY > h + pad) continue;

      let lx = X(p[0]), ly = Y(p[1]);
      path.moveTo(lx, ly);
      const last = p.length - 2;
      for (let k = 2; k <= last; k += 2) {
        const sx = X(p[k]), sy = Y(p[k + 1]);
        if (k < last && Math.abs(sx - lx) + Math.abs(sy - ly) < minStepPx) continue;
        path.lineTo(sx, sy);
        lx = sx; ly = sy;
        hasSeg = true;
      }
    }
    return hasSeg ? path : null;
  };

  // Draw order: non-chosen routes first, chosen route last so it sits on top.
  const order = routes.map((_, i) => i).filter(i => i !== chosen);
  if (!overview) order.push(chosen);

  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.setLineDash([]);

  for (const i of order) {
    const path = buildRoutePath(routes[i]);
    if (!path) continue;
    const isChosen = i === chosen;
    const color = routeColor(i);
    const width = overview ? 2.6 : isChosen ? 4.8 : 1.6;
    const alpha = overview ? 0.9 : isChosen ? 1 : 0.22;

    if (isChosen) {
      // Halo keeps the focused route readable over overlapping faded paths.
      ctx.globalAlpha = 0.95;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = width + 3;
      ctx.stroke(path);
    }

    ctx.globalAlpha = alpha;
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke(path);

    targets.push({ routeIndex: i, side, color, path, hitWidth: Math.max(10, width + 6) });
  }

  ctx.restore();
  // Return top-most hit targets first; test with ctx.isPointInStroke(t.path, px, py)
  // (pass CSS offsetX/offsetY * devicePixelRatio when ctx is DPR-scaled).
  return targets.reverse();
}


let reversedDetail=false
function swapSides(){
 const old=$('cfg0').value
 $('cfg0').value=$('cfg1').value
 $('cfg1').value=old
 vehicles(0);vehicles(1)
}
let anchor=0
const pointsOnly=()=>isFleet()&&$('dots').checked
const vehicleFor=i=>run(i).findIndex(r=>r.includes(anchor))
function pointInfo(){
 if(!isFleet())return
 $('fitPick').disabled=$('clearPick').disabled=!anchor
 $('picked').textContent=''
 if(pointsOnly()){
   $('hint').textContent='Mỗi màu là một xe trong từng bản đồ. Bấm một điểm để làm nổi các điểm cùng xe. Ở chế độ A/B, hai bên cùng theo dõi điểm bạn chọn.'
   if(d.jobs)showPicked()
   if(!anchor)return
   if(d.jobs)return
   const a=vehicleFor(0),b=vehicleFor(1)
   $('picked').textContent='Điểm #'+anchor+' · A xe '+(a+1)+' · '+km(sum(run(0)[a]))+(view==='split'?' / B xe '+(b+1)+' · '+km(sum(run(1)[b]))+' · '+common(run(0)[a],run(1)[b]).length+' điểm chung':'')
 }
}
function regionFit(){
 const region=$('region').value
 if(region==='all')return fit('all')
 if(d.groups){
   const radius=region==='city'?21500:7500
   return frame([10669200-radius,1078200-radius,10669200+radius,1078200+radius])
 }
 frame(d.points.filter((_,id)=>id&&(id-1)%6===Number(region)).flat().map(v=>v*1e5))
}
$('region').innerHTML=towns.map((name,i)=>'<option value="'+i+'">'+name+'</option>').join('')+'<option value="all">Toàn vùng</option>'
$('region').value='0'
$('region').onchange=()=>{anchor=0;pointInfo();regionFit()}
$('clearPick').onclick=()=>{anchor=0;pointInfo();draw()}
$('fitPick').onclick=()=>{
 if(anchor)frame((view==='split'?[0,1]:[0]).flatMap(i=>run(i)[vehicleFor(i)].slice(1,-1).flatMap(id=>d.points[id].map(v=>v*1e5))))
}
$('dots').onchange=()=>{anchor=0;if(!$('dots').checked)$('region').value='all';setView(view)}
let ctx, view='fleet', targets=[[],[]]
const surfaces=[canvas,$('second')]
const isFleet=()=>view==='fleet'||view==='split'
function setView(mode){
 if(reversedDetail&&mode!=='detail'){swapSides();reversedDetail=false;match()}
 if(anchor&&mode==='detail'){
   $('truck0').value=vehicleFor(0)
 }
 if(anchor&&mode==='overlay'){
   for(const i of [0,1])$('truck'+i).value=vehicleFor(i)
 }
 view=mode
 $('explorer').className=mode+(['fleet','detail'].includes(mode)?' single':'')
 for(const k of ['fleet','detail','split','overlay'])$(k).className=k===mode?'on':''
 $('hint').textContent={
 fleet:'Mỗi màu là một xe. Bấm tuyến để xem thứ tự giao. Đổi cấu hình A để xem đội khác.',
 detail:'Xe đang chọn có số thứ tự giao. Bấm tuyến mờ để chuyển xe.',
 split:'Hai bản đồ cùng vùng nhìn. Màu xe chỉ có ý nghĩa trong từng phương án. Bấm tuyến để xem chi tiết.',
 overlay:'Hai xe thuộc hai phương án riêng. A nét liền, B nét đứt. Số trên bản đồ là thứ tự giao.'
 }[mode]
 $('va').checked=$('vb').checked=true
 refresh()
}
for(const mode of ['fleet','detail','split','overlay'])$(mode).onclick=()=>setView(mode)
let d, selected, focusLeg, hits=[], scale=1,cx=0,cy=0,w,h
const run=i=>d.runs[$('cfg'+i).value]
const route=i=>run(i)[+$('truck'+i).value]
const legs=r=>r.slice(1).map((b,j)=>d.legs[[r[j],b]])
const visibleLegs=r=>$('hideDepot').checked?legs(r).slice(1,-1):legs(r)
function hull(points){
 const sorted=points.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1])
 function half(seq){
   const out=[]
   for(const p of seq){
     while(out.length>=2){
       const a=out.at(-2),b=out.at(-1)
       if((b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]))break
       out.pop()
     }
     out.push(p)
   }
   return out.slice(0,-1)
 }
 return half(sorted).concat(half(sorted.reverse()))
}
function shade(route,color,active){
 const poly=hull(route.slice(1,-1).map(id=>d.points[id]))
 if(poly.length<3)return
 ctx.save()
 ctx.beginPath()
 line(poly.flat().map(v=>v*1e5))
 ctx.closePath()
 ctx.fillStyle=ctx.strokeStyle=color
 ctx.globalAlpha=active?.23:.105
 ctx.fill()
 ctx.globalAlpha=active?.95:.45
 ctx.lineWidth=active?2.2:1
 ctx.stroke()
 ctx.restore()
}
$('hulls').onchange=draw
$('hideDepot').onchange=()=>{if(isFleet())draw();else fit()}
const areaName=id=>d.groups&&d.groups[id]!=='legacy'?({urban:'Đô thị',scatter:'Rải rác',road:'Trục đường',far:'Xa',overlap:'Giao thoa'})[d.groups[id]]:towns[(id-1)%6]
const sum=(r,k=1)=>legs(r).reduce((a,l)=>a+l[k],0)
const km=m=>fmt(m/1000,3)+' km'
const common=(a,b)=>a.filter(x=>x&&b.includes(x))
function initMap(){
 const next=archive[typeof scenario==='undefined'?n:scenario]
 if(d===next)return
 reversedDetail=false
 d=next
 $('scope').textContent=fmt(n)+' điểm · Tuyến cuối của các lượt hợp lệ và R1. Bộ lọc thời gian và khởi tạo bên trên chỉ áp dụng cho biểu đồ và bảng kết quả.'
 if(d.groups){
   $('scope').textContent='500 điểm · 50 xe · 10 điểm/xe · Mỗi màu chỉ có ý nghĩa trong một phương án.'
   $('region').innerHTML='<option value="all">Toàn vùng</option><option value="city">TP.HCM và vùng ven</option><option value="core">Trung tâm TP.HCM</option>'
   $('region').value='all'
 }
 if(d.jobs)$('scope').textContent='500 đơn · Mỗi xe chạy một chuyến · Xếp hạng theo chi phí, gồm tiền mở xe và quãng đường.'
 anchor=0
 const ranking=rows.filter(r=>r.size===n&&r.valid).sort((a,b)=>d.jobs?Number(!!a.change)-Number(!!b.change)||a.vnd-b.vnd:a.total_m-b.total_m)
 const best=ranking[0],key=r=>r.config==='R1'?'R1':r.config+'/'+r.budget
 $('winner').innerHTML=d.jobs?headline(best):'<b>Ngắn nhất trong các lượt hợp lệ · '+fmt(n)+' điểm</b><br>'+label(best)+' · '+best.budget+' s · <b>'+km(best.total_m)+'</b> · giảm '+km(best.baseline-best.total_m)+' so với R1'
 const opts=ranking.map((r,j)=>'<option value="'+key(r)+'">'+(j?'':'★ ')+label(r)+' · '+(r.change?'sau ghép':r.budget+' s')+' · '+(d.jobs?fmt(r.vnd)+' ₫':km(r.total_m))+'</option>').join('')+(d.groups?'':'<option value="R1">R1 gốc</option>')
 $('configs').innerHTML=['A','B'].map((s,i)=>'<div class="side"><b>'+s+'</b> <select aria-label="Cấu hình '+s+'" id="cfg'+i+'">'+opts+'</select> <select aria-label="Xe '+s+'" id="truck'+i+'"></select><div id="stats'+i+'"></div></div>').join('')
 for(const i of [0,1]){
   $('cfg'+i).value=i?key((d.jobs&&ranking.find(r=>r.fleet!==best.fleet))||ranking.find(r=>r.config!=='R1'&&r.config.includes('py')!==best.config.includes('py')&&r.budget===best.budget)||ranking[1]||best):key(best)
   $('cfg'+i).onchange=()=>{vehicles(i);match()}
   $('truck'+i).onchange=i?refresh:match
   vehicles(i)
 }
 setView(view)
 match()
}
function vehicles(i){
 const ordered=run(i).map((r,j)=>({j,m:sum(r),mixed:!d.groups&&new Set(r.slice(1,-1).map(x=>(x-1)%6)).size>1})).sort((a,b)=>b.m-a.m)
 $('truck'+i).innerHTML=ordered.map(o=>'<option value="'+o.j+'">Xe '+(o.j+1)+' · '+km(o.m)+(d.jobs?' · '+shortLoad(i,o.j):'')+(o.mixed?' · đa cụm':'')+'</option>').join('')
}
function match(){
 const a=route(0)
 const counts=run(1).map(b=>common(a,b).length)
 $('truck1').value=counts.indexOf(Math.max(...counts))
 refresh()
}
function refresh(){
 selected=[route(0),route(1)]
 const shared=common(...selected)
 $('match').textContent=shared.length+' điểm chung (◆). Khi đổi A, B tự chọn xe chung nhiều điểm nhất. Có thể chọn B thủ công. Số xe chỉ có ý nghĩa trong từng cấu hình.'
 selected.forEach((r,i)=>{
   const minutes=Math.round(sum(r,2)/60)
   if(d.jobs)showStats(i,r,minutes)
   else $('stats'+i).textContent=isFleet()?run(i).length+' xe · '+km(run(i).reduce((v,r)=>v+sum(r),0))+' · '+run(i).filter(r=>new Set(r.slice(1,-1).map(x=>(x-1)%6)).size>1).length+' xe đa cụm':km(sum(r))+' · '+Math.floor(minutes/60)+' giờ '+minutes%60+' phút lái · '+fmt(100000+5*sum(r))+' ₫'
   if(isFleet()&&d.groups&&!d.jobs){
     const stat=d.rows.find(r=>(r.config==='R1'?'R1':r.config+'/'+r.budget)===$('cfg'+i).value)
     $('stats'+i).textContent=km(stat.total_m)+' · '+fmt(stat.near_pct,1)+'% cùng xe với điểm gần nhất'
   }
   $('list'+i).innerHTML=legs(r).map((l,j)=>{
     const id=r[j+1],same=shared.includes(id)
     return '<button class="'+(same?'shared':'')+'"><span>'+(same?'◆ ':'')+(id?(j+1)+'. '+areaName(id)+' #'+id+(d.jobs?' · '+d.jobs[id][0]+' kg / '+d.jobs[id][1]+' L':''):'↩ Kho')+'</span><span>'+km(l[1])+'</span></button>'
   }).join('')
   Array.from($('list'+i).children).forEach((el,j)=>el.onclick=()=>inspect(i,j))
 })
 if(d.jobs)loadTable()
 pointInfo()
 if(isFleet())regionFit();else fit()
}
function inspect(i,j){
 $('v'+(i?'b':'a')).checked=true
 if(j===0||j===selected[i].length-2)$('hideDepot').checked=false
 focusLeg=[i,j]
 const r=selected[i],name=x=>x?areaName(x)+' #'+x:'Kho'
 $('legInfo').textContent='AB'[i]+' · '+name(r[j])+' → '+name(r[j+1])+' · '+km(legs(r)[j][1])
 document.querySelectorAll('.stops .active').forEach(el=>el.classList.remove('active'))
 $('list'+i).children[j].classList.add('active')
 frame(archive.paths[legs(selected[i])[j][0]])
 canvas.scrollIntoView({block:'nearest'})
}
function fit(mode){
 focusLeg=null
 $('legInfo').textContent=''
 document.querySelectorAll('.stops .active').forEach(el=>el.classList.remove('active'))
 if(mode==='all')frame(d.points.flat().map(v=>v*1e5))
 else if(mode==='local')frame((view==='detail'?selected[0]:selected.flat()).filter(Boolean).flatMap(id=>d.points[id].map(v=>v*1e5)))
 else frame((view==='detail'?[selected[0]]:selected).flatMap(r=>visibleLegs(r).length?visibleLegs(r).flatMap(l=>archive.paths[l[0]]):d.points[r[1]].map(v=>v*1e5)))
}
function frame(path){
 let left=Infinity,right=-Infinity,top=-Infinity,bottom=Infinity
 for(let j=0;j<path.length;j+=2){
   left=Math.min(left,path[j]);right=Math.max(right,path[j])
   bottom=Math.min(bottom,path[j+1]);top=Math.max(top,path[j+1])
 }
 cx=(left+right)/2;cy=(top+bottom)/2
 scale=Math.min(6,(canvas.clientWidth-72)/Math.max(1,right-left),(canvas.clientHeight-72)/Math.max(1,top-bottom))
 draw()
}
const X=x=>w/2+(x-cx)*scale*.983,Y=y=>h/2+(cy-y)*scale
function line(p){
 ctx.moveTo(X(p[0]),Y(p[1]))
 for(let k=2;k<p.length;k+=2)ctx.lineTo(X(p[k]),Y(p[k+1]))
}
function stroke(paths,color,width){
 ctx.beginPath();paths.forEach(line);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()
}
function draw(){
 if(!selected)return
 hits=[]
 paint(canvas,0)
 if(view==='split')paint(surfaces[1],1)
}
function paint(canvas,side){
 ctx=canvas.getContext('2d')
 w=canvas.clientWidth;h=canvas.clientHeight
 const ratio=devicePixelRatio||1
 canvas.width=w*ratio;canvas.height=h*ratio;ctx.scale(ratio,ratio)
 ctx.lineJoin='round';ctx.lineCap='round'
 base.forEach((layer,i)=>stroke(layer,['#aad7e7','#fff','#e3d6b9'][i],[3,1,1.6][i]))
 if($('hulls').checked){
   if(isFleet()){
     const chosen=pointsOnly()&&anchor?vehicleFor(side):-1
     run(side).forEach((r,i)=>{if(chosen<0||chosen===i)shade(r,routeColor(i),chosen===i)})
   }else{
     if($('va').checked)shade(selected[0],colors[0],true)
     if(view==='overlay'&&$('vb').checked)shade(selected[1],colors[1],true)
   }
 }
 targets[side]=view==='overlay'||pointsOnly()?[]:fleetLayer(ctx,run(side),isFleet()?-1:+$('truck0').value,side)
 if(isFleet()){
   const chosen=pointsOnly()&&anchor?vehicleFor(side):-1
   const order=run(side).map((_,i)=>i).filter(i=>i!==chosen)
   if(chosen>=0)order.push(chosen)
   order.forEach(index=>{
     const route=run(side)[index]
     ctx.globalAlpha=chosen<0||chosen===index?1:.13
     ctx.fillStyle=routeColor(index)
     for(const id of route.slice(1,-1)){
       const [x,y]=d.points[id]
       const px=X(x*1e5),py=Y(y*1e5)
       if(pointsOnly())hits.push({x:px,y:py,side,id})
       ctx.beginPath();ctx.arc(px,py,pointsOnly()?(chosen===index?8:scale>.03?5.5:3):3.4,0,Math.PI*2);ctx.fill()
       if(pointsOnly()&&anchor===id){ctx.strokeStyle='#162936';ctx.lineWidth=5;ctx.stroke()}
       ctx.lineWidth=1;ctx.strokeStyle='white';ctx.stroke()
     }
   })
 }
 ctx.globalAlpha=1
 const show=[!isFleet()&&$('va').checked,view==='overlay'&&$('vb').checked]
 if(focusLeg&&show[focusLeg[0]])stroke([archive.paths[legs(selected[focusLeg[0]])[focusLeg[1]][0]]],'#ffbd31',12)
 selected.forEach((r,i)=>{
   if(!show[i])return
   ctx.setLineDash(i?[8,7]:[])
   stroke(visibleLegs(r).map(l=>archive.paths[l[0]]),colors[i],i?3:5)
   ctx.setLineDash([])
 })
 ctx.font='bold 12px Segoe UI';ctx.textAlign='center';ctx.lineWidth=4;ctx.strokeStyle='#ffffff';ctx.fillStyle='#42565b'
 ;[[106.36,10.365],[106.41,10.534],[105.778,10.029],[106.828,10.945],[107.24,10.926],[106.69,10.785],[106.6568,10.9805]].forEach(([x,y],i)=>{
   if(pointsOnly()&&scale>.03)return
   const a=[towns[i]||'Kho Thủ Dầu Một',X(x*1e5),Y(y*1e5)+(i===6?-16:28)]
   ctx.strokeText(...a);ctx.fillText(...a)
 })
 selected.forEach((r,i)=>{
   if(!show[i])return
   r.slice(1,-1).forEach((id,j)=>{
     const [lon,lat]=d.points[id],x=X(lon*1e5),y=Y(lat*1e5)
     const offset=show[1-i]&&selected[1-i].includes(id)?(i?10:-10):0
     hits.push({x:x+offset,y,i,j})
     ctx.beginPath();ctx.arc(x+offset,y,10,0,Math.PI*2);ctx.fillStyle=colors[i];ctx.fill();ctx.lineWidth=1.5;ctx.stroke()
     ctx.fillStyle='white';ctx.fillText(j+1,x+offset,y+4)
   })
 })
 ctx.fillStyle='#153446';ctx.fillRect(X(d.points[0][0]*1e5)-6,Y(d.points[0][1]*1e5)-6,12,12)
}
function zoom(f,x=w/2,y=h/2){
 const next=Math.min(12,Math.max(.003,scale*f))
 cx+=(x-w/2)*(1/scale-1/next)/.983;cy-=(y-h/2)*(1/scale-1/next);scale=next;draw()
}
let drag
for(const [side,canvas] of surfaces.entries()){
canvas.onwheel=e=>{e.preventDefault();zoom(e.deltaY>0?.78:1.28,e.offsetX,e.offsetY)}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,cx,cy]}
canvas.onpointermove=e=>{
 if(!drag)return
 cx=drag[2]-(e.clientX-drag[0])/scale/.983;cy=drag[3]+(e.clientY-drag[1])/scale;draw()
}
canvas.onpointerup=e=>{
 if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<4){
   if(pointsOnly()){
     const dist=p=>Math.hypot(p.x-e.offsetX,p.y-e.offsetY)
     const nearest=hits.filter(p=>p.side===side&&dist(p)<11).sort((a,b)=>dist(a)-dist(b))[0]
     anchor=nearest?.id||0
     pointInfo();draw();drag=null;return
   }
   const hit=hits.reverse().find(p=>Math.hypot(p.x-e.offsetX,p.y-e.offsetY)<11)
   if(hit)inspect(hit.i,hit.j)
   else{
     const c=canvas.getContext('2d')
     const found=targets[side].find(t=>{
       c.lineWidth=t.hitWidth
       return c.isPointInStroke(t.path,e.offsetX*devicePixelRatio,e.offsetY*devicePixelRatio)
     })
     if(found){
       if(side){
         swapSides()
         reversedDetail=true
       }
       $('truck0').value=found.routeIndex
       setView('detail')
       match()
     }
   }
 }
 drag=null
}
canvas.onpointercancel=()=>drag=null
}
$('sync').onclick=match
for(const k of ['va','vb'])$(k).onchange=draw
for(const k of ['fit','local','all'])$(k).onclick=()=>{if(isFleet())$('region').value='all';fit(k)}
$('plus').onclick=()=>zoom(1.6)
$('minus').onclick=()=>zoom(.625)
new ResizeObserver(draw).observe(canvas)
