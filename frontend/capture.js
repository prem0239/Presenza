/* Local camera, opt-in recognition and multi-view consolidation. */
let stream, generation=0
const el=id=>document.getElementById(id)
export function stopMedia(){
 generation++
 stream?.getTracks().forEach(track=>track.stop())
 stream=null
}
async function camera(video,front=true){
 stopMedia()
 const start=generation
 if(!navigator.mediaDevices)throw Error('Use HTTPS or localhost to access the camera.')
 const local=await navigator.mediaDevices.getUserMedia({video:{facingMode:front?'user':'environment',width:{ideal:1920}},audio:false})
 if(start!==generation||!video.isConnected){local.getTracks().forEach(t=>t.stop());throw Error('Camera closed.')}
 stream=local
 video.srcObject=stream
 await video.play()
}
function frame(source,max=1920){
 const w=source.videoWidth||source.width,h=source.videoHeight||source.height
 if(!w||!h||w*h>24000000)throw Error('Use a clear image of up to 24 MP.')
 const canvas=document.createElement('canvas')
 const ratio=Math.min(1,max/Math.max(w,h))
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)
 canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height)
 return canvas.toDataURL('image/jpeg',.92)
}
async function imageFile(file){
 if(!file||!['image/png','image/jpeg'].includes(file.type)||file.size>10000000)throw Error('Choose a JPG or PNG under 10 MB.')
 const pic=await createImageBitmap(file,{imageOrientation:'from-image'})
 try{return frame(pic,5200)}finally{pic.close()}
}
const payload=url=>url.split(',')[1]
function report(e){
 const node=document.querySelector('#dialog .feedback')
 if(node)node.textContent=e.message
}
function handle(node,func,event='click'){
 node.addEventListener(event,async e=>{
  node.disabled=true
  try{await func(e)}catch(err){report(err)}finally{node.disabled=false}
 })
}
export async function scan(){
 if(!('BarcodeDetector' in window))throw Error('Enter the code manually.')
 const target=el('scanner')
 target.innerHTML='<video playsinline muted></video>'
 const video=target.querySelector('video')
 const reader=new BarcodeDetector({formats:['qr_code']})
 await camera(video,false)
 const timer=generation
 async function find(){
  if(timer!==generation)return
  try{
   const code=(await reader.detect(video)).find(c=>/^[0-9]{8}$/.test(c.rawValue))
   if(code&&target.isConnected){
    target.closest('form').elements.code.value=code.rawValue
    stopMedia();target.replaceChildren();return
   }
   setTimeout(find,250)
  }catch{stopMedia();report(Error('Scanning unavailable. Enter the code manually.'))}
 }
 find()
}
export function photoReview(ui,me,roll,done){
 const {modal,esc,select,api}=ui
 const photos=[]
 const people=roll.people.map(p=>[p.student,p.name+' · '+p.email])
 let current=0
 modal('Review classroom photos',`<p>Only include consenting adults. Keep faces clear and evenly lit. Photos stay on this device unless you explicitly run recognition.</p>
 <div class="actions"><label class="button upload">Add photos<input id="add" type="file" accept="image/jpeg,image/png" multiple></label><button id="camera">Open camera</button><button id="snap" hidden>Capture</button><button id="return">Back to roll</button></div>
 <video id="view" playsinline muted hidden></video><div id="pages" class="actions"></div>
 <div id="preview"></div><div id="bioActions" hidden>${me.vision?'<label class="check"><input type="checkbox" id="agree"> Everyone in this image is an adult and consented to server analysis.</label><button id="analyze">Analyze current photo</button>':'<p>Manual review · Automatic recognition is off. Select a face in the photo to tag it.</p>'}</div>
 <div id="tags"></div><div class="line"><b id="chosen"></b><button id="apply" class="primary" disabled>Apply to draft</button></div>`,true)
 function choices(){
  const ids=photos.flatMap(p=>p.faces.map(f=>f.student).filter(Boolean))
  const set=new Set(ids)
  el('chosen').textContent=`${set.size} unique students · ${ids.length-set.size} repeated views merged`
  el('apply').disabled=!set.size
  return set
 }
 function draw(){
  const p=photos[current]
  el('pages').innerHTML=photos.map((_,i)=>`<button class="${i===current?'primary':''}" data-index="${i}">Photo ${i+1}</button>`).join('')
  el('pages').querySelectorAll('button').forEach(b=>b.onclick=()=>{current=Number(b.dataset.index);draw()})
  el('bioActions').hidden=!p
  if(el('agree'))el('agree').checked=false
  if(!p)return
  const labels={review:'Review',match:'Match',quality:'Low quality',unknown:'Unknown',manual:'Manual'}
  el('preview').innerHTML=`<p>Select a face to add a manual tag. Choose a student below for each confirmed face.</p><div class="picture"><img alt="Classroom view ${current+1}" src="${p.url}">${p.faces.map((f,i)=>{
   const [x,y,w,h]=f.box
   return `<button aria-label="Go to face ${i+1}" data-face="${i}" class="box ${f.category}" style="left:${100*x}%;top:${100*y}%;width:${100*w}%;height:${100*h}%">${i+1}</button>`
  }).join('')}</div>`
  el('preview').querySelector('img').onclick=e=>{
   const r=e.target.getBoundingClientRect()
   p.faces.push({category:'manual',box:[Math.min(.92,Math.max(0,(e.clientX-r.x)/r.width-.04)),Math.min(.87,Math.max(0,(e.clientY-r.y)/r.height-.065)),.08,.13]})
   draw()
  }
  el('tags').innerHTML=p.faces.map((f,i)=>`<div class="row"><div><b>${i+1} · ${labels[f.category]}</b><small>${esc(f.reason)} ${f.score!=null?'Cosine '+f.score:''}</small></div>${select('Assign face '+(i+1),'face'+i,[['','Skip'],...people],f.student)}<button data-remove="${i}">Remove</button></div>`).join('')
  el('tags').querySelectorAll('select').forEach((node,i)=>node.onchange=()=>{
   if(node.value&&p.faces.some((f,j)=>i!==j&&f.student===node.value)){
    node.value=p.faces[i].student||'';report(Error('This student is already assigned in this photo.'));return
   }
   p.faces[i].student=node.value;choices()
  })
  el('tags').querySelectorAll('button').forEach(b=>b.onclick=()=>{p.faces.splice(Number(b.dataset.remove),1);draw()})
  el('preview').querySelectorAll('button').forEach(b=>b.onclick=()=>el('tags').querySelector('[name=face'+b.dataset.face+']').focus())
  choices()
 }
 function add(url){
  if(photos.length>=8)throw Error('Apply these photos before adding more.')
  photos.push({url,faces:[]});current=photos.length-1;draw()
 }
 handle(el('add'),async e=>{for(const file of e.target.files)add(await imageFile(file));e.target.value=''},'change')
 handle(el('camera'),async()=>{await camera(el('view'),false);el('view').hidden=false;el('snap').hidden=false})
 handle(el('snap'),()=>{add(frame(el('view')));stopMedia();el('view').hidden=el('snap').hidden=true})
 if(el('analyze'))handle(el('analyze'),async()=>{
  if(!el('agree').checked)throw Error('Confirm consent before submitting a photo.')
  const p=photos[current]
  if(p.faces.length&&!confirm('Replace tags on this photo with new suggestions?'))return
  const result=await api('photos/'+roll.lecture.id,{image:payload(p.url),all_consented:true})
  p.faces=result.faces
  if(el('preview'))draw()
  if(!p.faces.length)report(Error('No faces detected. Try another photo or tag manually.'))
 })
 el('return').onclick=()=>done(new Set())
 el('apply').onclick=()=>done(choices())
 choices()
}
async function wav(file){
 if(!file||file.size>3000000)throw Error('Select a short mono PCM WAV recording under 3 MB.')
 const bytes=new Uint8Array(await file.arrayBuffer())
 let raw=''
 for(let i=0;i<bytes.length;i+=4096)raw+=String.fromCharCode(...bytes.subarray(i,i+4096))
 return btoa(raw)
}
export function enrollment(ui,kind,days){
 const face=kind==='face'
 ui.modal('Enroll '+kind,`<p>${face?'Use three different, sharp photos of yourself. Face forward, then turn slightly to either side.':'Choose three clear mono 16-bit PCM WAV recordings, each 2–15 seconds.'}</p>
 <p>Presenza extracts encrypted templates for attendance review for up to ${days} days. Raw samples are processed in memory. Your administrator must verify your identity. Withdraw under My account or ask for manual attendance instead.</p>
 ${[1,2,3].map(i=>`<label>Sample ${i}<input type="file" class="sample" ${face?'accept="image/jpeg,image/png" capture="user"':'accept=".wav"'}></label>`).join('')}
 <label class="check"><input type="checkbox" id="consent"> I am 18 or older and freely consent to this processing.</label><button id="enroll" class="primary">Submit for approval</button>`)
 handle(el('enroll'),async()=>{
  if(!el('consent').checked)throw Error('Consent is required.')
  const samples=[]
  for(const input of document.querySelectorAll('.sample')){
   samples.push(face?payload(await imageFile(input.files[0])):await wav(input.files[0]))
  }
  await ui.api('biometrics/'+kind+'/enroll',{samples,consent:true,adult:true})
  ui.close();await ui.render();ui.toast('Submitted for verification')
 })
}
export async function challenge(ui,id,me){
 const result=await ui.api('challenge/'+id,{})
 const voice=me.voice&&me.consent.some(c=>c.kind==='voice'&&c.approved)
 ui.modal('Teacher-reviewed check-in',`<p>Complete three views within 90 seconds. Motion alone cannot establish liveness.</p><video id="live" playsinline muted></video>
 ${voice?'<label>Optional voice evidence · mono PCM WAV<input id="record" type="file" accept=".wav"></label>':''}
 <button id="take" class="primary">Capture facing forward</button>`)
 const video=el('live'), frames=[]
 await camera(video)
 handle(el('take'),async()=>{
  frames.push(payload(frame(video,960)))
  if(frames.length<3){
   el('take').textContent=frames.length===1?'Turn slightly '+result.action+' and capture':'Face forward again and capture'
   return
  }
  stopMedia()
  const file=el('record')?.files[0]
  el('take').hidden=true
  await ui.api('challenge/'+id+'/verify',{id:result.id,frames,voice:file?await wav(file):''})
  ui.close();await ui.render();ui.toast('Submitted to teacher')
 })
}
