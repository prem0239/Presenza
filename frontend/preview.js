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
  teacher:"Show a QR code, then use the student view to check in on this screen. You can edit the roll and export the results.",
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
