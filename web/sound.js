// commentateur : un seul lecteur audio, debloque par le premier appui (OK ou clic)
let soundOn=true,ready=false,playing=false,voiceId='',blocked='',queue=[],watchdog=0;
try{soundOn=localStorage.getItem('sons')!=='non'}catch(e){}
const au=new Audio();au.preload='auto';
let voix=100;try{const v=parseInt(localStorage.getItem('voix'),10);if(v>=0&&v<=100)voix=v}catch(e){}
function setVoix(d){voix=Math.max(0,Math.min(100,voix+d));au.volume=voix/100;$('#vv').textContent=voix+' %';
  try{localStorage.setItem('voix',voix)}catch(e){}}
// musique de fond : un second lecteur ; coupée par défaut sur la TV, qui ne mélange pas toujours deux sons
const bg=new Audio();bg.loop=true;bg.preload='auto';let bgTrack='';
let mus=location.pathname==='/tv'?0:40;try{const v=parseInt(localStorage.getItem('musique'),10);if(v>=0&&v<=100)mus=v}catch(e){}
function bgLevel(){bg.volume=mus/100*(playing?.3:1)}   // plus bas pendant les annonces
function setMus(d){mus=Math.max(0,Math.min(100,mus+d));bgLevel();$('#mv').textContent=mus+' %';
  try{localStorage.setItem('musique',mus)}catch(e){}}
function music(track,phase){
  if(phase==='play'&&track&&mus>0){
    if(bgTrack!==track){bgTrack=track;bg.src='/music?n='+encodeURIComponent(track)}
    if(bg.paused){const p=bg.play();if(p)p.catch(()=>{})}}
  else if(!bg.paused)bg.pause();
  if(!['play','pause','resume'].includes(phase)&&bg.currentTime)bg.currentTime=0;
  bgLevel()}
$('#mm').onclick=()=>setMus(-5);$('#mp').onclick=()=>setMus(5);setMus(0);
$('#vm').onclick=()=>setVoix(-5);$('#vp').onclick=()=>setVoix(5);setVoix(0);
function sndLabel(){$('#snd').textContent=!soundOn?t('sound.off'):ready?t('sound.on'):blocked?t('sound.blocked',{reason:blocked}):t('sound.enable')}
// la voix fait partie de l'adresse : le navigateur ne rejoue pas l'annonce d'une autre langue
const sayUrl=files=>'/say?f='+files.join(',')+'&v='+encodeURIComponent(voiceId);
function done(){clearTimeout(watchdog);playing=false;next()}
function next(){clearTimeout(watchdog);const it=queue.shift();if(!it){playing=false;bgLevel();return}playing=true;bgLevel();
  au.loop=!!it.loop;au.src=it.url||sayUrl(it.files);watchdog=it.loop?0:setTimeout(done,20000);
  const pr=au.play();if(pr)pr.then(()=>{ready=true;blocked='';sndLabel()}).catch(e=>{blocked=e.name;if(e.name==='NotAllowedError'){ready=false;queue=[];playing=false;clearTimeout(watchdog)}else done();sndLabel()})}
au.onended=done;au.onerror=done;
function say(files,important=true){if(!soundOn||!ready)return;
  if(!important&&queue.length)return;
  queue.push({files,important});
  if(queue.length>3)queue=queue.filter(i=>i.important).slice(-3);
  if(!playing)next()}
function sayNow(files){queue=[];playing=false;say(files)}
// sirene : un son a part, qui remplace tout le reste (un seul lecteur, plus sur sur une TV)
function playNow(url,loop){if(!soundOn||!ready)return false;queue=[{url,loop,important:true}];playing=false;next();return true}
function hush(){queue=[];clearTimeout(watchdog);au.pause();au.loop=false;playing=false;bgLevel()}
const sirenUrl=(name,secs)=>'/siren?n='+encodeURIComponent(name)+'&s='+secs;
let sirenOn=false;
let wasReady=false;
function unlock(){if(!soundOn||ready||playing)return;queue=[{files:['fx-beep','armed'],important:true}];next()}
function unlockNow(){if(soundOn)ready=true}
addEventListener('keydown',unlock,true);addEventListener('click',()=>{wasReady=ready;unlock()},true);
$('#snd').onclick=()=>{if(soundOn&&!wasReady){if(ready)return;unlock();return}
  soundOn=!soundOn;try{localStorage.setItem('sons',soundOn?'oui':'non')}catch(e){}
  if(soundOn){ready=false;playing=false;unlock()}else{queue=[];au.pause();playing=false;ready=false}sndLabel()};
let seen=null,koTimer=0,lastLeft=null;
const eventText=e=>t(e.key,e.vars);
function banner(text,ms){const k=$('#ko');k.textContent=text;k.hidden=true;void k.offsetWidth;k.hidden=false;
  clearTimeout(koTimer);koTimer=setTimeout(()=>k.hidden=true,ms)}
function announce(s){
  const fresh=seen===null?[]:s.feed.filter(e=>e.id>seen);seen=Math.max(seen||0,...s.feed.map(e=>e.id));
  const msg=fresh.find(e=>e.kind==='out')||fresh.find(e=>e.kind==='down');
  if(msg)banner(eventText(msg),3000);
  const top=s.cues.length?s.cues[s.cues.length-1].id:0;
  const o=s.opts,final=s.phase==='play'&&o.siren_at>0&&o.duration>o.siren_at&&s.left<=o.siren_at;
  const quiet=final&&o.siren_loop||s.phase==='play'&&s.left<=10&&o.duration>15;   // sir\u00e8ne et d\u00e9compte : aucune annonce par-dessus
  // fin de partie (chrono, score atteint ou bouton Arreter) : annonce immediate, le palmares suit
  if(['play','pause','resume'].includes(prev)&&(s.phase==='closing'||s.phase==='sync'||s.phase==='over')){sayNow(['end']);
    banner(t(s.goal.hit?'banner.goal':'banner.end'),4000)}
  if(sirenOn&&s.phase==='play'&&!final){hush();sirenOn=false}
  if(lastCue!==null&&!quiet)s.cues.filter(c=>c.id>lastCue).forEach(c=>say(c.files,c.important));
  lastCue=Math.max(lastCue||0,top);
  const tick=s.left!==lastLeft;
  if(s.phase==='countdown'){if(prev!=='countdown'&&s.left>6)say(['ready']);if(tick&&s.left>0&&s.left<=5)sayNow(['count-'+s.left])}
  if(s.phase==='resume'&&s.resume_in>0&&s.resume_in!==lastResume)sayNow(['count-'+s.resume_in]);
  lastResume=s.resume_in;
  if(s.phase==='play'){if((prev==='countdown'||prev==='resume')&&!final)sayNow(['go']);
    if(!final&&tick&&lastLeft>60&&s.left<=60&&s.opts.duration>90)say(['one-minute']);
    if(!final&&tick&&lastLeft>30&&s.left<=30&&s.opts.duration>45)say(['thirty']);
    if(!(final&&o.siren_loop)&&tick&&s.left>0&&s.left<=5)sayNow(['fx-beep'])}
  if(final&&!sirenOn&&s.left>0)sirenOn=playNow(sirenUrl(o.siren,o.siren_loop?s.left:4),o.siren_loop);
  if(sirenOn&&s.phase==='pause')hush();
  if(s.phase!=='play')sirenOn=false;
  lastLeft=s.left}
let lastCue=null,lastResume=0;
