import {supportsKeys, useKey} from './passkeys.js'
import {previewHome, previewBar, guide, lab, showPhone, showScreen} from './preview.js'
import {photoReview, enrollment, challenge, scan, stopMedia} from './capture.js'
const $ = s => document.querySelector(s)
const app = $('#app'), dialog = $('#dialog')
const esc = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const paths = {
 overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 classes:'M3 5q4-2 9 1 5-3 9-1v15q-4-2-9 0-5-2-9 0z M12 6v14',
 lectures:'M4 5h16v16H4z M8 3v5m8-5v5M4 11h16M8 15l3 3 5-5',
 reports:'M3 3v18h18M8 16v-4m5 4V5m5 11V8',
 requests:'M6 3h12v18H6z M10 8h4m-4 4h4m-4 4h2',
 admin:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6z M8 12l3 3 5-6',
 settings:'M3 7h7m4 0h7M3 17h11m4 0h3M10 4v6h4V4zm4 10v6h4v-6z',
 inbox:'M4 18v-8a8 8 0 1 1 16 0v8H4zm6 3h4',
 logout:'M9 4H3v16h6m5-13 5 5-5 5M8 12h11',
 theme:'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11z',
 menu:'M3 6h18M3 12h18M3 18h18',plus:'M12 4v16M4 12h16', arrow:'M4 12h16m-6-6 6 6-6 6',
 close:'M5 5l14 14M19 5 5 19', refresh:'M21 4v6h-6M3 20v-6h6M4 9a8 8 0 0 1 16-1M20 15a8 8 0 0 1-16 1',
 photo:'M3 7h4l2-3h6l2 3h4v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 check:'M4 12l5 5L20 6',people:'M4 21v-3a6 6 0 0 1 12 0v3M14 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M17 4a4 4 0 0 1 0 7m1 3q4 1 3 7'
}
const icon = name => `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]||''}"/></svg>`
const brand = `<div class="brand"><img src="/mark.svg" alt="">Presenza</div>`
const button=(action,label,id='',cls='',symbol='')=>`<button type="button" class="${cls}" data-act="${action}" data-id="${esc(id)}">${symbol?icon(symbol):''}${esc(label)}</button>`
const ib=(action,title,name)=>`<button type="button" class="icon" aria-label="${title}" title="${title}" data-act="${action}">${icon(name)}</button>`
const field=(label,name,type='text',value='',extra='required')=>`<label>${esc(label)}<input type="${type}" name="${name}" value="${esc(value)}" ${extra}></label>`
const select=(label,name,values,chosen='')=>`<label>${esc(label)}<select name="${name}">${values.map(v=>{
 const [id,text] = Array.isArray(v)?v:[v,v]
 return `<option value="${esc(id)}" ${String(chosen)===String(id)?'selected':''}>${esc(text)}</option>`
}).join('')}</select></label>`
const submit = label => `<button type="submit" class="primary">${esc(label)} ${icon('arrow')}</button>`
const form=(action,body,label='Save',id='')=>`<form data-kind="${action}" data-id="${esc(id)}">${body}<div class="error" role="alert"></div>${submit(label)}</form>`
const badge = text => `<span class="badge ${['Present','Live','approved','Active'].includes(text)?'green':['Absent','declined','Suspended'].includes(text)?'red':['Pending verification','Requires review','pending','Late'].includes(text)?'amber':''}">${esc(text||'Unmarked')}</span>`
const empty = (title,hint='') => `<div class="empty"><strong>${esc(title)}</strong><p>${esc(hint)}</p></div>`
const heading = (title,action='') => `<div class="line"><h2>${esc(title)}</h2><div class="actions">${action}</div></div>`
const table = (cols,rows,placeholder='No records yet')=>rows.length?`<div class="scroll"><table><thead><tr>${cols.map((c,i)=>`<th><button class="sort" type="button" data-sort="${i}">${esc(c)} <span>↕</span></button></th>`).join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>`<td>${v}</td>`).join('')+'</tr>').join('')}</tbody></table></div>`:empty(placeholder)
const search = (label='Search rows') => `<input type="search" aria-label="${label}" placeholder="${label}" class="search">`
const pct = x=>x==null?'—':x+'%'
let me, data, list, page='overview', version=0, selected='', auth={}, config={}, modalTimer, toastTimer, offset=0
let filters={}, adminPage=0, query='', reportData
const student=()=>me.user.role==='student'
const manager=()=>['superadmin','admin','teacher'].includes(me.user.role)
const admin=()=>['superadmin','admin'].includes(me.user.role)
const time=t=>new Date(t*1000).toLocaleString('en-IN',{timeZone:me.org.zone,day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})
const state=l=>l.closed?'Closed':Date.now()/1000<l.starts?'Scheduled':Date.now()/1000>=l.ends?'Ended':'Live'
const statuses=['Present','Absent','Late','Excused','On leave','Pending verification','Requires review']
const viewTitles={overview:'Overview',classes:'Classes',lectures:'Attendance',requests:'Requests',reports:'Reports',admin:'Administration',inbox:'Notifications',settings:'My account'}
const roles={admin:'Administrator',superadmin:'Super administrator',teacher:'Teacher',head:'Department head',student:'Student'}
const theme=()=>ib('theme','Switch colour mode','theme')
document.documentElement.dataset.theme=localStorage.getItem('theme')||'light'
function toast(text,error=false){
 clearTimeout(toastTimer)
 $('#toast').textContent=text
 $('#toast').className=error?'show danger':'show'
 toastTimer=setTimeout(()=>$('#toast').className='',4600)
}
function modal(title,body,wide=false){
 clearInterval(modalTimer)
 stopMedia()
 dialog.className=wide?'wide':''
 dialog.innerHTML=`<div class="line"><h2 id="dialog-title">${esc(title)}</h2>${ib('dismiss','Close','close')}</div>${body}<div class="error feedback" role="alert"></div>`
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
function close(){dialog.close();stopMedia();clearInterval(modalTimer);dialog.replaceChildren()}
dialog.addEventListener('cancel',e=>{e.preventDefault();close()})
async function api(path,body){
 const r=await fetch('/api/'+path,{method:body?'POST':'GET',headers:{'X-Presenza':'1','Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
 if(!r.ok){
  const message=(await r.json().catch(()=>({}))).detail||'Request failed. Please retry.'
  if(r.status===401 && me && path!=='login'){close();me=null;signIn()}
  throw new Error(message)
 }
 return r.json()
}
function signIn(mode='login'){
 if(config.preview){app.innerHTML=previewHome(brand,theme,icon);return}
 const login=mode==='login', activate=mode==='activate', register=mode==='register'
 const title=login?'Welcome back':activate?'Verify your account':register?'Join your institution':'Reset your password'
 const subtitle=login?'Sign in to your attendance workspace.':activate?'Enter the one-time code sent to your email.':register?'Create a student account with your institution code.':'Request a code to set your password or activate an invitation.'
 const mail=config.local_mail&&!login?'<p class="note">Local mail is saved in the server’s data/outbox folder.</p>':''
 app.innerHTML=`<main class="welcome">
 <header>${brand}${theme()}</header>
 <section class="hero"><div><div class="eyebrow"><span></span> Campus attendance</div>
 <h1>Intelligent attendance.<br><em>Effortless management.</em></h1>
 <p>Run a live roll call, review classroom photos and follow attendance across every class.</p></div><img src="/campus.svg" alt=""></section>
 <section class="signin"><div><h2>${title}</h2><p>${subtitle}</p>${mail}
 ${form(mode,field('Institution code','org','text',auth.org,'required pattern="[a-z][a-z0-9\\-]{2,31}" placeholder="campus" autocapitalize="none"')+
 field('Email address','email','email',auth.email,'required autocomplete="email" placeholder="you@college.edu"')+
 (activate?field('Full name','name')+field('Email code','code','text','','required inputmode="numeric" maxlength="8"'):'')+
 (login||activate?field(activate?'New passphrase · 15+ characters':'Password','password','password','',login?'required autocomplete="current-password"':'required minlength="15" autocomplete="new-password"'):'')+
 (login?`<div class="line"><details><summary>Authenticator code</summary>${field('Six-digit code','otp','text','','inputmode="numeric" maxlength="6"')}</details>${button('auth','Forgot password?','recover','link')}</div>`:''),
 login?'Sign in':activate?'Confirm account':'Send email code')}
 ${login&&supportsKeys?button('keyLogin','Sign in with a passkey','','pass'):''}
 <div class="signin-links">${login?button('auth','Create student account','register','link')+button('auth','Use invitation code','activate','link'):button('auth','Back to sign in','login','link')}</div>
 </div></section><footer>Presenza &nbsp; / &nbsp; Built by Prem Bhoi</footer></main>`
}
async function initialize(){
 try{
 config=await api('config')
 if(config.preview&&location.hash.startsWith('#check/'))return showPhone(app,brand,theme,api,esc)
 me=await api('me');await render()}catch(e){
 if(config.preview&&e.message.includes('Demo ended')||e.message.includes('sign in')||e.message.includes('Sign in'))signIn()
 else app.innerHTML=empty('Could not open Presenza',e.message)+button('retry','Retry')
 }
}
function primary(){
 return student()?button('join','Join class','','primary','plus'):manager()?data.classes.length?button('schedule','Start attendance','','primary','plus'):button('create','New class','','primary','plus'):''
}
function shell(){
 const nav=Object.keys(viewTitles).filter(k=>(k!=='admin'||admin())&&(k!=='settings'||!config.preview)).map(key=>`<button type="button" data-act="nav" data-id="${key}" class="${page===key?'active':''}" title="${viewTitles[key]}">${icon(key)}<span>${viewTitles[key]}</span>${key==='inbox'&&me.notices.some(n=>!n.seen)?'<i></i>':''}</button>`).join('')
 app.innerHTML=`<section class="workspace"><aside>${brand}<div class="org"><small>Institution</small><b>${esc(me.org.name)}</b></div>
 <nav>${nav}</nav><div class="account"><div class="initial">${esc(me.user.name[0])}</div><div><b>${esc(me.user.name)}</b><small>${roles[me.user.role]}</small></div>${ib('logout','Sign out','logout')}</div></aside>
 <div class="work"><header>${ib('menu','Toggle navigation','menu')}<strong>${viewTitles[page]}</strong><div class="actions">${ib('refresh','Refresh','refresh')}${theme()}${ib('navInbox','Notifications','inbox')}</div></header>
 ${config.preview?previewBar(me.user.role,button):''}
 <main id="content" tabindex="-1"><div class="loading">Loading workspace…</div></main></div></section>`
}
async function render(next=page){
 const ticket=++version
 if(page!==next){selected='';offset=0;filters={};query='';adminPage=0}
 page=next
 me=await api('me')
 const [classes,lectures]=await Promise.all([api('classes'),api('lectures?page='+offset)])
 if(ticket!==version)return
 data=classes;list=lectures
 shell()
 const main=$('#content')
 try{
 let body
 if(page==='overview')body=overview(await api('stats'))
 if(page==='classes')body=selected?await members(selected):classList()
 if(page==='lectures')body=lecturesPage()
 if(page==='requests')body=requests(await api('requests'))
 if(page==='reports')body=reports(await api('stats?'+new URLSearchParams(filters)))
 if(page==='admin')body=administration(await api('admin?page='+adminPage+'&q='+encodeURIComponent(query)))
 if(page==='settings')body=settings()
 if(page==='inbox')body=notices()
 if(ticket===version)main.innerHTML=body
 }catch(e){main.innerHTML=empty('Could not load this page',e.message)+button('refresh','Try again')}
}
function chart(stats){
 const points=stats.recent
 if(!points.length)return empty('No final decisions yet','The trend appears after recorded attendance.')
 return `<div class="chart" style="--target:${stats.summary.target}%"><div class="target"></div>${points.map((p,i)=>`<button data-act="chart" data-id="${i}" aria-label="${esc(p.title)} ${p.rate}%" title="${esc(p.title)} · ${p.rate}%" style="--height:${p.rate}%" class="${p.rate<stats.summary.target?'short':''}"><span>${Math.round(p.rate)}%</span></button>`).join('')}</div>
 <div class="line"><small>${time(points[0].starts).split(',')[0]}</small><small id="point">Target ${stats.summary.target}%</small><small>${time(points.at(-1).starts).split(',')[0]}</small></div>`
}
function summary(stats){
 const s=stats.summary
 return `<div class="metrics">${[[student()?'My attendance':'Attendance rate',pct(s.rate),'reports'],['Classes',data.classes.length,'classes'],[student()?'Lectures attended':'Live sessions',student()?s.attended:list.filter(l=>state(l)==='Live').length,'lectures'],[student()?'Pending review':'Students below target',student()?stats.pending:stats.below_target,'requests']].map(([label,n,sym])=>`<div class="metric"><div class="line">${label}${icon(sym)}</div><strong>${n}</strong></div>`).join('')}</div>`
}
function overview(stats){
 reportData=stats
 const upcoming=list.filter(l=>['Live','Scheduled'].includes(state(l))).sort((a,b)=>a.starts-b.starts)
 return `<div class="line top"><div><span class="eyebrow">${esc(new Date().toLocaleDateString('en-IN',{timeZone:me.org.zone,weekday:'long',month:'long',day:'numeric'}))}</span>
 <h1>${config.preview?esc(roles[me.user.role]+' overview'):'Hello, '+esc(me.user.name.split(' ')[0])}</h1></div>${primary()}</div>
 ${config.preview?guide(me.user.role,button,list.find(l=>state(l)==='Live'&&l.method==='qr'&&l.title==='Machine learning lab')):''}
 ${summary(stats)}
 ${student()&&stats.summary.shortage?`<div class="note">Below ${stats.summary.target}% · ${recommendation(stats.summary)} ${button('nav','Open calculator','reports','link')}</div>`:''}
 <div class="twocol"><section class="panel">${heading('Attendance trend',button('nav','View reports','reports','link'))}<p>Last ${stats.recent.length} lectures with recorded outcomes</p>${chart(stats)}</section>
 <section class="panel">${heading('Your schedule',button('nav','View all','lectures','link'))}<p>${esc(me.org.zone)}</p>
 ${upcoming.length?upcoming.slice(0,4).map(l=>`<div class="row"><div><b>${esc(l.title)}</b><small>${esc(l.subject)} · ${time(l.starts)}</small></div>${badge(state(l))}</div>`).join(''):empty('No upcoming lectures',manager()?'Start a session now or schedule one for later.':'Your upcoming sessions will appear here.')}</section></div>
 <section class="panel">${heading('Recent attendance',button('nav','All sessions','lectures','link'))}${lectureRows(list.filter(l=>l.starts<=Date.now()/1000).slice(0,6))}</section>`
}
function lectureRows(rows){
 return table(['Lecture','Class','Start','Window',student()?'Status':'Present / roster','Action'],rows.map(l=>{
 const live=state(l)==='Live'
 let buttons=''
 if(student()){
  if(live&&l.method!=='manual'&&!l.status)buttons+=button('checkin','Check in',l.id,'primary')
  buttons+=button('petition',l.starts>Date.now()/1000?'Request leave':'Request',l.id,'link')
 }else{
  if(manager()&&live&&l.method==='qr')buttons+=button('qr','Show QR',l.id,'primary')
  buttons+=button('roll',manager()?'Open roll':'View roll',l.id)
 }
 return [`<b>${esc(l.title)}</b><small>${esc(l.subject)}</small>`,esc(l.name),time(l.starts),badge(state(l)),student()?badge(l.status):`${l.attended} / ${l.size}${l.pending?'<small>'+l.pending+' to review</small>':''}`,`<div class="actions">${buttons}</div>`]
 }),'No sessions found')
}
function lecturesPage(){
 return `${heading('Attendance sessions',primary())}<p>Times in ${esc(me.org.zone)}. Unmarked students stay unmarked when the window closes.</p>
 <section class="panel">${search('Find a lecture, class or status')}${lectureRows(list)}
 <div class="actions">${offset?button('previous','Newer'):''}${list.length===100?button('next','Older'):''}</div></section>`
}
function classList(){
 return heading(student()?'My classes':'Classes',student()?primary():manager()?button('create','New class','','primary','plus'):'')+
 (data.classes.length?`<div class="cards">${data.classes.map(c=>`<section class="panel course"><div class="line"><div class="glyph">${icon('classes')}</div>${student()?badge(c.status):'<small>'+c.size+' enrolled</small>'}</div>
 <h2>${esc(c.subject)}</h2><p>${esc(c.name)} · ${esc(c.teacher_name)}</p>
 <div class="actions">${student()?'':button('members','Class list',c.id)}${manager()?button('schedule','Take attendance',c.id,'primary'):''}</div></section>`).join('')}</div>`:empty('No classes yet',student()?'Enter a joining code from your teacher.':'Create your first class to begin.'))
}
async function members(cid){
 const c=data.classes.find(x=>x.id===cid),rows=await api('classes/'+cid+'/members')
 return button('backClasses','← All classes','','link')+heading(esc(c.subject)+' · '+esc(c.name),manager()?button('announce','Announcement',cid)+button('schedule','Start attendance',cid,'primary'):'')+
 `<section class="panel"><div class="line"><div>Join code &nbsp; <code>${esc(c.code)}</code></div>${manager()?button('rotate','Replace code',cid,'link'):''}</div></section>
 <section class="panel">${search('Find a student')}${table(['Student','Email','Enrollment','Action'],rows.map(p=>[esc(p.name),esc(p.email),badge(p.status),manager()?`<div class="actions">${p.status!=='approved'?button('approve','Approve',p.id,'primary'):''}${p.status!=='declined'?button('decline',p.status==='approved'?'Remove':'Decline',p.id):''}</div>`:'—']),'No students have requested to join yet.')}</section>`
}
function recommendation(s){
 if(s.needed===null)return 'The target cannot be reached with the current absences.'
 return s.needed?`Attend the next ${s.needed} consecutive lectures to reach the target.`:`You can miss ${s.can_miss} more lectures and stay at or above target.`
}
function reports(stats){
 reportData=stats
 const s=stats.summary
 const value=t=>t?new Date(t*1000).toISOString().slice(0,10):''
 const params = new URLSearchParams(filters)
 return heading('Attendance reports',['pdf','csv','xlsx'].map(t=>`<a class="button" href="/api/export/${t}?${esc(params)}" download>${t.toUpperCase()}</a>`).join(''))+
 `<section class="panel">${form('filter',select('Class','cid',[['','All classes'],...data.classes.map(c=>[c.id,c.subject+' · '+c.name])],filters.cid)+
 field('From · UTC','from','date',value(filters.since),'')+field('Through · UTC','to','date',value(filters.until),'')+
 (student()?field('Target %','target','number',s.target,'min="1" max="100" required')+
 field('Planned lectures','future','number',filters.future||0,'min="0" max="10000" required')+
 field('Planned misses','missed','number',filters.missed||0,'min="0" max="10000" required'):''),'Apply')}</section>
 <section class="panel">${heading(student()?'Attendance calculator':'Attendance trend')}<h1>${pct(s.rate)}</h1>
 <p>${s.attended} attended of ${s.total} counted · ${stats.unmarked} unmarked · ${stats.pending} pending review</p>
 ${student()?`<div class="note">${recommendation(s)} Projected rate ${pct(s.projected)}. Shortage at today’s total is ${s.shortage}.</div>`:''}
 ${chart(stats)}</section>
 <section class="panel">${heading('By subject')}${table(['Class','Subject','Attended','Counted','Rate','To target'],stats.classes.map(c=>[esc(c.name),esc(c.subject),c.attended,c.total,pct(c.rate),c.needed??'Unreachable']))}
 <p>Late counts as attended. Only Present, Late and Absent affect percentages. Projections assume the same rules for future lectures.</p></section>
 ${student()?'':`<section class="panel">${heading('Below '+s.target+'%'+(stats.low.length===200?' · First 200 course records':''))}${table(['Student','Class','Subject','Rate'],stats.low.map(u=>[esc(u.name),esc(u.section),esc(u.subject),pct(Math.round(1000*u.attended/u.total)/10)]),'No students below the target in this range.')}</section>`}`
}
let requestsCache=[]
function requests(rows){
 requestsCache=rows
 return heading('Leave and corrections')+`<section class="panel">${search()}${table(['Student','Lecture','Type','Reason','Status','Decision'],rows.map(r=>[esc(r.name),esc(r.title),esc(r.kind),esc(r.reason),badge(r.state),manager()&&r.state==='pending'?button('decision','Review',r.id):'—']),'No requests yet')}</section>`
}
function notices(){
 return heading('Notifications',me.notices.some(n=>!n.seen)?button('read','Mark all read'):'')+
 `<section class="panel">${me.notices.map(n=>`<div class="row"><div>${esc(n.body)}<small>${time(n.created)}</small></div>${n.seen?'':badge('New')}</div>`).join('')||empty('Your inbox is empty')}</section>`
}
let adminData
function administration(d){
 adminData=d
 return heading('Institution',config.preview?'':button('policy','Policy')+(d.can_provision?button('institution','New institution'):'')+button('invite','Invite person','','primary','plus'))+
 `<div class="metrics">${d.stats.map(s=>`<div class="metric"><span>${roles[s.role]}</span><strong>${s.n}</strong></div>`).join('')}</div>
 <section class="panel">${heading('People',config.preview?'':button('import','Import CSV'))}
 ${form('peopleSearch',field('Search by name or email','q','search',query,''),'Search')}
 ${table(['Name','Email','Role','Access','Action'],d.people.map(u=>[esc(u.name),esc(u.email),roles[u.role],badge(!u.active?'Suspended':u.verified?'Active':'Invited'),config.preview||['admin','superadmin'].includes(u.role)?'—':button('person','Manage',u.id)]))}
 <div class="actions">${adminPage?button('prevPeople','Previous'):''}${d.more?button('nextPeople','Next'):''}</div></section>
 <section class="panel">${heading('Academic catalog',button('catalog','Add entry'))}
 ${table(['Type','Name or date','Action'],data.catalog.map(r=>[esc(r.kind),esc(r.name),button('remove','Remove',r.id,'link')]),'Add departments, subjects, rooms and holidays here.')}</section>
 <section class="panel">${heading('Recognition and storage')}<p>${d.storage===null?'Check PostgreSQL storage in your database console.':(d.storage/1048576).toFixed(2)+' MB main database file, excluding the write-ahead log.'}</p>
 <p>${d.recognition.map(r=>esc(r.category)+' · '+r.n).join(' &nbsp; ')||'No photo analyses recorded.'}</p>
 ${table(['Student','Evidence','After supervised verification'],d.pending.map(r=>[esc(r.name),esc(r.kind),button('bioApprove','Approve enrollment',r.kind+'/'+r.person)]),'No pending biometric enrollments.')}</section>
 <section class="panel">${heading('Recent audit history')}${search('Filter the last 100 events')}${table(['Time','Actor','Event','Details'],d.audit.map(r=>[time(r.created),esc(r.name||'System'),esc(r.event),esc(Object.entries(r.details).map(([k,v])=>k+' · '+(typeof v==='object'?JSON.stringify(v):v)).join(' / '))]))}</section>`
}
function settings(){
 const u=me.user
 return heading('My account',button('logout','Sign out'))+
 `<div class="twocol"><section class="panel">${heading(roles[u.role])}<p>${esc(u.email)} · ${esc(me.org.id)}</p>${form('profile',field('Display name','name','text',u.name),'Save name')}</section>
 <section class="panel">${heading('Two-step verification')}<p>Use an authenticator app when you sign in.</p>
 ${button('mfa',me.mfa?'Disable authenticator':'Set up authenticator')}</section></div>
 <section class="panel">${heading('Passkeys',supportsKeys?button('addKey','Add passkey'):'')}
 <p>${supportsKeys?'Verify with your device to sign in. An enabled authenticator code is still required.':'To add a passkey, use a compatible browser and configure localhost or an HTTPS domain.'}</p>
 ${u&&me.passkeys.length?table(['Name','Added','Last used','Action'],me.passkeys.map(k=>[esc(k.name),time(k.created),k.last_used?time(k.last_used):'Never',button('removeKey','Remove',k.id)])):''}</section>
 ${student()?`<section class="panel">${heading('Biometric consent')}<p>Optional for adult participants. Request teacher check-in at any time. Approved templates expire within ${me.org.retention} days.</p>
 ${['face','voice'].map(k=>{const c=me.consent.find(r=>r.kind===k)
 return `<div class="row"><div><b>${k==='face'?'Face':'Voice'}</b><small>${c?(c.approved?'Approved':'Awaiting approval')+' · expires '+time(c.expires):'No template stored'}</small></div><div class="actions">${c?button('revoke','Delete',k):''}${(k==='face'?me.face_enroll:me.voice)?button('enroll',c?'Replace':'Enroll',k):'Unavailable'}</div></div>`}).join('')}</section>`:''}
 <section class="panel">${heading('Signed-in devices',button('allout','Sign out everywhere'))}
 ${table(['Device','Signed in','Expires'],me.sessions.map(s=>[esc(s.device),time(s.created),time(s.expires)]))}</section>
 <section class="panel">${heading('Login history')}${table(['Time','Activity'],me.logins.map(r=>[time(r.created),esc(r.event)]))}</section>`
}
let activeRoll, photoStudents
function drawRoll(r){
 const l=r.lecture
 const editable=manager()&&l.starts<=Date.now()/1000
 const rows=r.people.map((p,i)=>[`<b>${esc(p.name)}</b><small>${esc(p.email)}</small>`,esc(p.method||'—'),editable?select('Status · '+p.name,'s'+i,[['','Unmarked'],...statuses],p.status||''):badge(p.status)])
 const body=search('Search roster')+table(['Student','Source','Attendance'],rows,'No students on this lecture roster.')+
 `<p id="totals"></p>`+(editable&&rows.length?field('Reason for corrections','reason','text','','maxlength="250"')+
 '<label class="check"><input required type="checkbox" name="confirmed"> I reviewed the changes and confirm these decisions.</label>':'')
 modal(l.title,`<div class="line">${badge(state(l))}<div class="actions">${!config.preview&&editable&&state(l)==='Live'?button('photo','Review photos','','','photo'):''}${manager()&&!l.closed?button('end','Close session',l.id):''}</div></div>`+
 (editable&&rows.length?form('roll',body,'Save attendance',l.id):body),true)
 totals()
}
function totals(){
 const el=$('#totals')
 if(!el||!activeRoll)return
 const counts={}
 for(const s of dialog.querySelectorAll('select[name^=s]')){
  const k=s.value||'Unmarked'
  counts[k]=(counts[k]||0)+1
 }
 el.textContent=Object.entries(counts).map(([k,n])=>k+' '+n).join('   ·   ')
}
async function openRoll(id){
 activeRoll=await api('lectures/'+id+'/roll')
 photoStudents=new Set()
 drawRoll(activeRoll)
}
async function qr(id){
 if(config.preview)return showScreen(id,{api,modal,button,esc,render},timer=>{
  clearInterval(modalTimer)
  modalTimer=timer
 })
 const q=await api('lectures/'+id+'/qr')
 modal('Live check-in',`<div class="qr"><img alt="Current attendance QR" src="data:image/png;base64,${q.image}"><h1>${q.code}</h1><p id="countdown"></p>${config.preview?button('demoScan','Try as student',id,'primary')+'<small>Transfers this code on the same screen. No camera needed.</small>':''}</div>`)
 const tick=async()=>{
  const sec=q.expires-Math.floor(Date.now()/1000)
  if(sec<=0){
   clearInterval(modalTimer)
   try{if(dialog.open&&$('#countdown'))await qr(id)}catch(e){close();toast(e.message,true)}
  }else if($('#countdown'))$('#countdown').textContent='Code changes in '+sec+' seconds'
 }
 modalTimer=setInterval(tick,1000);tick()
}
const bioUI={modal,close,api,button,esc,toast,render,select,field}
function showForm(name,title,fields,label,id){modal(title,form(name,fields,label,id))}
const kinds=['department','course','semester','year','subject','room','holiday']
async function switchView(role){
 await api('demo/start',{role})
 close()
 selected='';filters={};query='';offset=adminPage=0
 await render('overview')
}
async function act(a,id){
 switch(a){
 case 'keyLogin':return showForm(a,'Sign in with a passkey',
  field('Institution code','org','text',$('.signin [name=org]').value,'required autocapitalize="none"')+
  field('Authenticator code if enabled','otp','text','','inputmode="numeric" maxlength="6"'),'Use passkey')
 case 'addKey':case 'removeKey':return showForm(a,a==='addKey'?'Add a passkey':'Remove a passkey',
  (a==='addKey'?field('Device name','name','text','','required maxlength="45"'):'<p>This will also sign you out on other devices.</p>')+
  field('Current password','password','password','', 'required autocomplete="current-password"')+
  (me.mfa?field('Fresh authenticator code','otp'):''),
  a==='addKey'?'Register passkey':'Confirm removal',id)
 case 'demo':return switchView(id)
 case 'lab':return lab({api,modal,esc,form,field,table,badge})
 case 'demoQR':{
  const course=data.classes.find(c=>c.subject==='Machine Learning')
  const l=await api('lectures',{class_id:course.id,method:'qr',title:'Machine learning lab',minutes:30,request_id:crypto.randomUUID()})
  await render('overview')
  return qr(l.id)
 }
 case 'demoScan':{
  const q=await api('demo/'+id+'/screen')
  if(!dialog.open||!$('#countdown'))return
  if(q.seconds<5){
   await new Promise(resolve=>setTimeout(resolve,q.seconds*1000+250))
   if(!dialog.open||!$('#countdown'))return
   return act('demoScan',id)
  }
  await switchView('student')
  const l=list.find(x=>x.id===id)
  if(!l||l.status)return toast(l?.status?'Your attendance is already recorded.':'This student is outside the roster.')
  await act('checkin',id)
  dialog.querySelector('[name=code]').value=q.code
  return
 }
 case 'theme':{
  const next=document.documentElement.dataset.theme==='dark'?'light':'dark'
  document.documentElement.dataset.theme=next;localStorage.setItem('theme',next);return
 }
 case 'auth':signIn(id);return
 case 'retry':return initialize()
 case 'menu':$('.workspace').classList.toggle('toggle');return
 case 'navInbox':return render('inbox')
 case 'nav':if(id==='lectures')offset=0;selected='';return render(id)
 case 'refresh':return render()
 case 'next':offset++;return render()
 case 'previous':offset--;return render()
 case 'nextPeople':adminPage++;return render()
 case 'prevPeople':adminPage--;return render()
 case 'dismiss':close();return
 case 'logout':case 'allout':
  if(config.preview&&!confirm('End this demo and clear your temporary class?'))return
  if(a==='allout'&&!confirm('End all your active sessions?'))return
  await api('logout?everywhere='+(a==='allout'),{});location.replace('/');return
 case 'chart':{
  const r=reportData.recent[Number(id)]
  $('#point').textContent=r.title+' · '+r.attended+' / '+r.total+' · '+r.rate+'%';return
 }
 case 'create':
  return showForm('classes','New class',field('Class or section','name')+field('Subject','subject','text','','list="subjects" required')+
  `<datalist id="subjects">${data.catalog.filter(r=>r.kind==='subject').map(r=>`<option value="${esc(r.name)}"></option>`).join('')}</datalist>`+
  (admin()?select('Teacher','teacher',[['','Myself'],...data.teachers.map(t=>[t.id,t.name])]):'')+
  kinds.filter(k=>!['holiday','subject'].includes(k)).map(k=>{const opt=data.catalog.filter(c=>c.kind===k);return opt.length?select(k,k,[['','None'],...opt.map(o=>[o.id,o.name])]):''}).join(''),'Create class')
 case 'schedule':
  return showForm('lectures','Start attendance',select('Class','class_id',data.classes.map(c=>[c.id,c.subject+' · '+c.name]),id)+
  field('Lecture title','title')+select('Check-in method','method',[['manual',config.preview?'Teacher register':'Teacher register or photos'],['review','Student request with teacher review'],['qr','Rotating QR code']])+
  field('Window in minutes','minutes','number',30,'required min="1" max="480"')+
  field('Start in device time · leave blank for now','starts','datetime-local','',''),'Create session',crypto.randomUUID())
 case 'join':return showForm('join','Join class',field('Joining code','code'),'Request access')
 case 'members':selected=id;return render()
 case 'backClasses':selected='';return render()
 case 'rotate':if(confirm('Invalidate the old joining code?')){await api('classes/'+id+'/rotate',{});return render()}return
 case 'approve':case 'decline':
  if(a==='decline'&&!confirm('Remove or decline membership? Historical marks will stay.'))return
  await api('classes/'+selected+'/members/'+id,{approved:a==='approve'});return render()
 case 'announce':return showForm('announce','Class announcement',field('Message for enrolled students','text'),'Send to class',id)
 case 'roll':return openRoll(id)
 case 'qr':return qr(id)
 case 'photo':{
  const draft=activeRoll.people.map((p,i)=>dialog.querySelector('[name=s'+i+']')?.value??p.status)
  const reason=dialog.querySelector('[name=reason]')?.value
  return photoReview(bioUI,me,activeRoll,chosen=>{
   drawRoll(activeRoll)
   activeRoll.people.forEach((p,i)=>{
    const mark=dialog.querySelector('[name=s'+i+']')
    if(!mark)return
    if(chosen.has(p.student)){photoStudents.add(p.student);mark.value='Present'}
    else mark.value=draft[i]||''
   })
   if(dialog.querySelector('[name=reason]'))dialog.querySelector('[name=reason]').value=reason||''
   totals()
  })
 }
 case 'end':if(!confirm('End this window? Unsaved edits will be discarded. Unmarked students stay unmarked.'))return
  await api('lectures/'+id+'/close',{});close();return render()
 case 'checkin':{
  const l=list.find(x=>x.id===id)
  if(l.method==='qr'){
   showForm('checkin','Check in',field('Current eight-digit code','code','text','','required pattern="[0-9]{8}" inputmode="numeric"')+
   (!config.preview&&'BarcodeDetector' in window?button('scan','Scan QR code',id):'')+'<div id="scanner"></div>','Check in',id)
  }else modal('Request attendance',form('checkin','<p>Your teacher will review this check-in.</p>','Send request',id)+
    (me.vision&&me.consent.some(c=>c.kind==='face'&&c.approved)?button('challenge','Add face evidence',id):''))
  return
 }
 case 'scan':return scan()
 case 'challenge':return challenge(bioUI,id,me)
 case 'petition':return showForm('requests','New request',select('Type','kind',list.find(l=>l.id===id).starts>Date.now()/1000?['leave']:['correction','leave'])+field('Reason','reason'),'Submit request',id)
 case 'decision':{
  const r=requestsCache.find(x=>x.id===id)
  return showForm('decision','Review request',`<p>${esc(r.name)} · ${esc(r.reason)} · ${esc(r.status||'Unmarked')}</p>`+
    select('Decision','approve',[['true','Approve'],['false','Decline']])+(r.kind==='correction'?select('If approved','status',statuses.slice(0,5)):'')+
    field('Explanation','reason','text','','required minlength="4"'),'Save decision',id)
 }
 case 'read':await api('read',{});return render()
 case 'invite':return showForm('people','Invite person',field('Full name','name')+field('Email','email','email')+select('Role','role',['teacher','student','head',...(me.user.role==='superadmin'?['admin']:[])]),'Send invitation')
 case 'institution':return showForm('institutions','New institution',field('Institution code','org')+field('Institution name','name')+field('Administrator name','admin_name')+field('Administrator email','admin_email','email'),'Create and invite')
 case 'catalog':return showForm('catalog','Add academic entry',select('Type','kind',kinds)+field('Name or holiday date (YYYY-MM-DD)','name'),'Add entry')
 case 'remove':if(confirm('Remove this entry?')){await api('catalog/'+id+'/remove',{});return render()}return
 case 'import':return showForm('import','Import students','<p>Upload a CSV with the header name,email and up to 500 rows. Students use password recovery to activate their accounts.</p><label>CSV file<input type="file" required accept=".csv" name="file"></label>','Import students')
 case 'person':{
  const u=adminData.people.find(x=>x.id===id)
  return showForm('person',u.name,select('Access','active',[[1,'Active'],[0,'Suspended']],u.active)+select('Role','role',['student','teacher','head'],u.role)+'<p>Saving signs this person out. Suspension or a role change deletes biometric templates.</p>','Confirm change',id)
 }
 case 'policy':return showForm('policy','Institution policy',field('Name','name','text',me.org.name)+field('Attendance target %','target','number',me.org.target,'required min="1" max="100"')+
 field('Timezone','zone','text',me.org.zone)+field('Evidence retention days','retention','number',me.org.retention,'min="1" max="365" required')+
 select('Adult biometric enrollment','biometrics',[[0,'Off'],[1,'Allow on configured server']],me.org.biometrics)+'<p>Turning this off deletes stored templates. SMS and email are not used for classroom announcements.</p>','Save policy')
 case 'mfa':return showForm('mfa','Authenticator',field('Password','password','password')+(me.mfa?field('Authenticator code','otp'):''),me.mfa?'Disable':'Begin setup',me.mfa?'disable':'begin')
 case 'bioApprove':if(confirm('Did you supervise the capture and verify this adult’s identity in person?')){await api('biometrics/'+id.replace('/','/approve/'),{});return render()}return
 case 'enroll':return enrollment(bioUI,id,me.org.retention)
 case 'revoke':if(confirm('Permanently delete this template and withdraw consent?')){await api('biometrics/'+id+'/revoke',{});return render()}return
 }
}
async function save(f){
 const kind=f.dataset.kind,id=f.dataset.id
 const values=Object.fromEntries(new FormData(f))
 if(['keyLogin','addKey','removeKey'].includes(kind)){
  await useKey(api,kind,values,id)
  close()
  await render(kind==='keyLogin'?'overview':'settings')
  if(kind!=='keyLogin')toast(kind==='addKey'?'Passkey registered':'Passkey removed')
  return
 }
 if(kind==='lab')return lab({api,modal,esc,form,field,table,badge},values.threshold,values.margin)
 if(['login','register','recover','activate'].includes(kind)){
  auth={org:values.org.trim().toLowerCase(),email:values.email}
  await api(kind,{...values,...auth})
  if(kind==='login')return render('overview')
  signIn(kind==='activate'?'login':'activate')
  toast(kind==='activate'?'Account ready. Sign in.':'Check your inbox. Existing users can request a new code.')
  return
 }
 let route=kind,body=values,message='Saved'
 if(kind==='filter'){
  if(values.from&&values.to&&values.from>values.to)throw Error('Check the date range.')
  if(Number(values.missed)>Number(values.future))throw Error('Planned misses exceed planned lectures.')
  filters={...values,since:values.from?Date.parse(values.from)/1000:0,until:values.to?Date.parse(values.to)/1000+86399:0}
  delete filters.from;delete filters.to
  return render()
 }
 if(kind==='peopleSearch'){query=values.q;adminPage=0;return render()}
 if(kind==='import'){
  if(values.file.size>200000)throw Error('CSV too large. Use up to 200 KB.')
  body={content:await values.file.text()}
 }
 if(kind==='lectures'){body.starts=values.starts?Math.floor(new Date(values.starts).getTime()/1000):0;body.request_id=id}
 if(kind==='person'){route='people/'+id;body.active=values.active==='1'}
 if(kind==='policy'){
  body.biometrics=values.biometrics==='1'
  if(me.org.biometrics&&!body.biometrics&&!confirm('Delete all biometric templates in this institution?'))return
 }
 if(kind==='announce')route='classes/'+id+'/announce'
 if(kind==='requests')body.lecture=id
 if(kind==='checkin'){route='lectures/'+id+'/checkin';message='Check-in recorded'}
 if(kind==='decision'){route='requests/'+id;body.approve=values.approve==='true';body.revision=requestsCache.find(r=>r.id===id).revision}
 if(kind==='mfa')body.action=id
 if(kind==='roll'){
  const marks=activeRoll.people.flatMap((p,i)=>{
   const status=values['s'+i]
   if(!status&&p.status)throw Error('Use a final status or Requires review for an existing record.')
   return status&&status!==p.status?[{student:p.student,status,revision:p.revision}]:[]
  })
  if(!marks.length)throw Error('Choose at least one changed status.')
  route='lectures/'+id+'/roll'
  body={marks:marks.map(m=>({...m,source:photoStudents.has(m.student)&&m.status==='Present'?'photo':'manual'})),reason:values.reason,confirmed:!!values.confirmed}
  message='Attendance saved'
 }
 const result=await api(route,body)
 if(kind==='mfa'&&result.uri){
  const secret=new URL(result.uri).searchParams.get('secret')
  return showForm('mfa','Confirm authenticator','<p>Enter this private setup key in your authenticator. Do not share it.</p><code>'+esc(secret)+'</code>'+field('Password','password','password')+field('Six-digit code','otp'),'Enable','enable')
 }
 close()
 if(kind==='classes'){await render('classes');selected=result.id;await render()}
 else if(kind==='lectures'){await render('lectures');if(state(result)==='Live')await openRoll(result.id)}
 else await render()
 toast(message)
}
function failure(e,f){
 const el=f?.querySelector('.error')||(dialog.open&&dialog.querySelector('.feedback'))
 if(el){el.textContent=e.message;el.scrollIntoView({block:'nearest'})}
 else toast(e.message,true)
}
document.addEventListener('click',async event=>{
 const sort=event.target.closest('button[data-sort]')
 if(sort){
  const body=sort.closest('table').tBodies[0],i=Number(sort.dataset.sort)
  const order=sort.dataset.order==='1'?-1:1
  sort.dataset.order=order
  body.append(...Array.from(body.rows).sort((a,b)=>order*a.cells[i].innerText.localeCompare(b.cells[i].innerText,undefined,{numeric:true})))
  return
 }
 const b=event.target.closest('button[data-act]')
 if(!b)return
 b.disabled=true
 try{await act(b.dataset.act,b.dataset.id)}catch(e){failure(e)}finally{b.disabled=false}
})
document.addEventListener('input',e=>{
 if(e.target.matches('.search')){
  const value=e.target.value.toLowerCase()
  for(const row of e.target.parentNode.querySelectorAll('tbody tr'))row.hidden=!row.textContent.toLowerCase().includes(value)
 }
 if(e.target.matches('select[name^=s]'))totals()
})
document.addEventListener('submit',async e=>{
 e.preventDefault()
 const f=e.target
 if(!f.dataset.kind)return
 const b=f.querySelector('[type=submit]')
 if(b.disabled)return
 b.disabled=true
 try{await save(f)}catch(err){failure(err,f)}finally{b.disabled=false}
})
initialize()
