// Presentation controls. The API independently restricts routes and isolates each visitor.
const views = [
 ['teacher', 'Teacher', 'Start a session and review the roll', 'lectures'],
 ['student', 'Student', 'Check in and plan your attendance', 'classes'],
 ['admin', 'Administrator', 'Review people, reports and audit history', 'admin']
]

export function previewHome(brand, theme, icon) {
 return `<main class="welcome showcase">
 <header>${brand}${theme()}</header>
 <section class="hero"><div><div class="eyebrow"><span></span> College demo</div>
 <h1>Intelligent attendance.<br><em>Effortless management.</em></h1>
 <p>Follow one lecture from a rotating QR code to a verified class register and a downloadable report.</p></div>
 <img src="/campus.svg" alt=""></section>
 <section class="signin"><div><h2>Choose a role</h2>
 <p>Start as a teacher, then switch roles to see how one class connects the whole college.</p>
 ${views.map(([id, label, hint, glyph])=>`<button class="choice" data-act="demo" data-id="${id}"><span>${icon(glyph)}</span><div><b>${label}</b><small>${hint}</small></div>${icon('arrow')}</button>`).join('')}
 <div class="sample-note">Fictional records only. Please leave out personal details. This temporary class resets after one hour or a server restart.</div>
 </div></section><footer>Presenza &nbsp; / &nbsp; Built by Prem Bhoi</footer></main>`
}

export function previewBar(role, button){
 return `<div class="demo-bar">
 <b>College demo</b>
 <div class="demo-roles" aria-label="Switch demo role">${views.map(([id,name])=>id===role?`<strong aria-current="true">${name}</strong>`:button('demo',name,id,'link')).join('')}</div>
 ${button('lab','AI lab','','link')}${button('logout','Reset','','link')}</div>`
}

export function guide(role, button, current){
 const explanations={
  teacher:"Display a QR code and check in as Learner 01. Then open the roll or export your report.",
  student:"You are Learner 01. Check in to a live lecture or use Reports to plan how many classes you need to attend.",
  admin:"Review activity across all three classes. The audit history records who changed a mark and when."
 }
 const action=role==='teacher'?(current?button('qr','Show demo QR',current.id,'primary'):button('demoQR','Run QR demo','','primary')):
  role==='student'?button('nav','View attendance','lectures','primary'):button('nav','View audit history','admin','primary')
 return `<section class="note guide"><div><b>Try the ${role==='admin'?'administrator':role} view</b><p>${explanations[role]} Use fictional data only.</p></div>${action}</section>`
}

export async function lab({api, modal, esc, form, field, table, badge}, threshold=75, margin=8){
 const {names,rows}=await api('demo/lab?'+new URLSearchParams({threshold,margin}))
 const count=rows.filter(r=>r.category==='match').length
 const panel=table(['Sample',...names,'Decision'],rows.map((r,i)=>[
  String(i+1),...r.scores.map(n=>n===r.score?`<b>${n.toFixed(2)}</b>`:n.toFixed(2)),
  r.student?'<span class="badge green">Match</span>'+' '+esc(r.student):badge(r.category==='review'?'Requires review':'Unknown')+' '+esc(r.reason)
 ]))
 const input=(label,name,v)=>field(label,name,'number',v,'min="1" max="100" required')
 modal('AI lab · One student, one match',`<p>These five samples use invented similarity scores. Presenza runs its matching algorithm without collecting faces or writing attendance.</p>
 ${form('lab',input('Minimum score × 100','threshold',threshold)+input('Minimum gap × 100','margin',margin),'Recalculate')}
 <div class="note"><b>${count} unique matches</b> · ${rows.length-count} left for review or unknown</div>
 ${panel}
 <p>The highest score in each row is bold. The gap is the difference between the two highest scores. Two samples can compete for one student. Only the stronger eligible sample wins.</p>
 <p>Try changing the minimum score to 95. These settings illustrate the algorithm and have no effect on the actual matching policy.</p>`,true)
}

export function showPhone(app, brand, theme, api, esc) {
 const [,org,lecture,tick,token]=location.hash.split('/')
 history.replaceState(null,'','/')
 app.innerHTML=`<main class="phone"><header>${brand}${theme()}</header><section class="panel">
 <div class="eyebrow">College demo</div><h1>Check in</h1><p>Record attendance for <b>Learner 01</b>, a fictional student on the presenter’s screen. No personal details are needed.</p>
 <button class="primary" id="phone-check">Check in as Learner 01</button><div role="status" id="phone-result"></div></section>
 <a class="button" href="/">Explore your own demo</a></main>`
 const btn=app.querySelector('#phone-check')
 btn.onclick=async()=>{
  btn.disabled=true
  const result=app.querySelector('#phone-result')
  try{
   const r=await api('demo/checkin',{org,lecture,tick:Number(tick),token})
   result.innerHTML=`<div class="note">Learner 01 · <b>${esc(r.status)}</b><br>Look at the teacher’s screen to see the result.</div>`
   btn.remove()
  }catch(err){result.textContent=err.message;btn.disabled=false}
 }
}

export async function showScreen(id, {api,modal,button,esc,render},stop){
 let tick=-1,deadline=0,busy=false,recorded=false
 modal('Live check-in','<div class="qr" id="screen" aria-live="polite">Preparing your QR code…</div>')
 const box=document.querySelector('#screen')
 async function refresh(){
  if(busy||!box.isConnected)return
  busy=true
  try{
   const data=await api('demo/'+id+'/screen?since='+tick)
   if(!box.isConnected)return
   if(data.status){
    stop()
    box.innerHTML=`<div class="note"><h1>${esc(data.status)}</h1>Learner 01 · Register updated</div><p>Check-in recorded. Repeated scans keep a single record.</p>${button('dismiss','View attendance','','primary')}`
    recorded=true
    await render('overview')
    return
   }
   deadline=Date.now()+data.seconds*1000
   if(data.tick!==tick){
    tick=data.tick
    box.innerHTML=`<img alt="Current attendance QR" src="data:image/png;base64,${data.image}">
    <h1>${esc(data.code)}</h1><p id="countdown"></p>
    ${data.eligible?button('demoScan','Try as student',id,'primary')+
     (data.paired?'<small>Scan with a phone camera to check in as Learner 01, or try it on this screen.</small>':'<small>Transfer the code on this screen. No camera needed.</small>'):
     '<small>Learner 01 is outside this roster. Use the teacher register.</small>'}`
   }
   countdown()
  }catch(err){if(box.isConnected&&!recorded){box.textContent=err.message;stop()}}
  finally{busy=false}
 }
 function countdown(){
  const el=box.querySelector('#countdown')
  if(el)el.textContent='Code changes in '+Math.max(0,Math.ceil((deadline-Date.now())/1000))+' seconds'
 }
 let cycles=0
 const timer=setInterval(()=>{
  countdown()
  if(deadline<=Date.now()||++cycles%3===0)refresh()
 },1000)
 stop(timer)
 await refresh()
}
