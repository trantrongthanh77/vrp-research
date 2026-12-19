// Exercise the generated report with a minimal DOM and canvas test double.
const assert=require('node:assert/strict')
const eleven=process.argv.includes('--r11')
const ten=process.argv.includes('--r10')
const html=require('fs').readFileSync('docs/experiments/'+(eleven?'R11':ten?'R10':'R8')+'.html','utf8')
global.Path2D=class{moveTo(){} lineTo(){}}
const elements={}
const noop=()=>{}
const node=id=>elements[id]??={
 clientWidth:900,clientHeight:430,checked:true,style:{setProperty:noop},
 classList:{add:noop,remove:noop},scrollIntoView:noop,
 getContext:()=>new Proxy({},{get:()=>noop}),
 set innerHTML(v){
   this.children=Array.from(v.matchAll(/<button/g),(_,j)=>node(id+'-'+j))
   if(v.startsWith('<option'))this.value=v.match(/value="([^"]+)"/)[1]
 }
}
node('time').value='30'
node('mode').value='all'
const script=html.split('<script>')[1].split('</script>')[0]
new Function('document','ResizeObserver','devicePixelRatio', 'assert',script+`
assert.equal(hull([[0,0],[1,0],[1,1],[0,1],[.5,.5]]).length,4)
for(const keyCase of (typeof scenario==='undefined'?[200,500,1000]:Object.keys(cases))){
 if(typeof scenario==='undefined')n=keyCase
 else scenario=keyCase
 render()
 $('dots').checked=true
 setView('fleet')
 assert.equal(hits.length,n)
 $('hideDepot').checked=true
 assert.equal(visibleLegs(route(0)).length,route(0).length-3)
 $('hideDepot').checked=false
 assert.equal(visibleLegs(route(0)).length,route(0).length-1)
 $('hideDepot').checked=true
 if(d.jobs){
   assert.equal(rowFor(0).vnd,Math.min(...rows.filter(r=>!r.change).map(r=>r.vnd)))
   assert.notEqual(rowFor(0).fleet,rowFor(1).fleet)
   for(const k in d.runs){
     $('cfg0').value=k
     $('cfg0').onchange()
     const trucks=statsFor(0)
     assert.equal(trucks.length,run(0).length)
     assert.equal(trucks.reduce((v,t)=>v+t.vnd,0),rowFor(0).vnd)
     run(0).forEach((r,j)=>{
       assert.equal(sum(r),trucks[j].meters)
       for(const [dim,name] of ['kg','liters'].entries()){
         assert.equal(r.reduce((v,x)=>v+d.jobs[x][dim],0),trucks[j][name])
         assert.ok(trucks[j][name]<=d.types[trucks[j].kind][name])
       }
     })
     const single=run(0).findIndex(r=>r.length===3)
     $('hideDepot').checked=true
     $('trucks').onclick({target:{dataset:{vehicle:String(single<0?1:single)}}})
     assert.ok(Number.isFinite(cx)&&Number.isFinite(cy))
     assert.equal(view,'detail')
     assert.equal(hits.length,route(0).length-2)
     $('list0').children[route(0).length-2].onclick()
     assert.equal($('hideDepot').checked,false)
     setView('fleet')
   }
   console.log(keyCase,'loads OK')
   continue
 }
 if(d.groups){
   assert.equal(d.groups.length,n+1)
   assert.equal($('cfg0').value.split('/')[0],rows.filter(r=>r.valid).sort((a,b)=>a.total_m-b.total_m)[0].config)
   assert.ok(rows.every(r=>!r.valid||r.near_pct>=0&&r.near_pct<=100))
 }
 assert.equal(sumFleet(),Math.min(...rows.filter(r=>r.size===n&&r.valid).map(r=>r.total_m)))
 function sumFleet(){return run(0).reduce((a,r)=>a+sum(r),0)}
 setView('split')
 assert.equal(hits.length,2*n)
 const tap={pointerId:1,clientX:2,clientY:3,offsetX:hits[0].x,offsetY:hits[0].y}
 canvas.setPointerCapture=()=>{}
 canvas.onpointerdown(tap);canvas.onpointerup(tap)
 assert.ok(anchor>0&&vehicleFor(1)>=0)
 $('fitPick').onclick()
 $('clearPick').onclick()
 $('dots').checked=false
 $('region').value='all'
 setView('fleet')
 assert.equal(targets[0].length,n/10)
 setView('split')
 assert.equal(targets[1].length,n/10)
 const left=$('cfg0').value,right=$('cfg1').value
 const noop=()=>{}; const panel=$('second')
 panel.setPointerCapture=noop
 panel.getContext=()=>new Proxy({},{get:(_,k)=>k==='isPointInStroke'?()=>true:noop})
 const event={pointerId:1,clientX:4,clientY:4,offsetX:4,offsetY:4}
 panel.onpointerdown(event)
 panel.onpointerup(event)
 assert.equal(view,'detail')
 assert.equal($('cfg0').value,right)
 setView('split')
 assert.equal($('cfg0').value,left)
 setView('detail')
 assert.equal(hits.length,10)
 setView('overlay')
 assert.equal(hits.length,20)
 for(const key in d.runs){
   const routes=d.runs[key]
   const [config,t]=key.split('/')
   const expected=key==='R1'?rows.find(r=>r.size===n).baseline:rows.find(r=>r.size===n&&r.config===config&&r.budget===+t).total_m
   assert.equal(routes.reduce((a,r)=>a+sum(r),0),expected)
   for(const r of routes)for(const [idx] of legs(r))assert.ok(archive.paths[idx].length>=4)
   $('cfg0').value=key
   $('cfg0').onchange()
   $('truck0').value='1'
   $('truck0').onchange()
   assert.equal(common(...selected).length,Math.max(...run(1).map(b=>common(route(0),b).length)))
   $('list1').children[10].onclick()
   $('local').onclick()
   $('plus').onclick()
 }
 console.log(keyCase,Object.keys(d.runs).length,'OK')
}
`)({getElementById:node,querySelectorAll:()=>[]},class{observe(){}},1,assert)

