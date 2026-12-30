const lastHp={};
let images=[],phase='',avatars=[];
const PICS=new Map();
// on garde les memes balises d'image d'un rafraichissement a l'autre (pas de clignotement)
function ava(key,p,pose,cls){
  if(!avatars.length)return null;
  const src='/avatar/'+p.avatar+'-'+pose+'-'+p.team+'.webp';let im=PICS.get(key);
  if(!im||im.dataset.src!==src){im=el('img',cls);im.dataset.src=src;im.src=src;im.alt='';PICS.set(key,im)}
  return im}
const battText=p=>p.batt_pct!=null?t('battery.percent',{pct:p.batt_pct}):p.batt!=null?t('battery.raw',{raw:p.batt}):t('battery.none');
// signal Bluetooth releve a la derniere annonce du blaster (avant la connexion)
const signal=r=>r==null?null:r>=-60?'strong':r>=-75?'medium':'weak';
const radioText=p=>p.rssi==null?'':' \u00b7 '+t('signal.line',{level:t('signal.'+signal(p.rssi)),rssi:p.rssi});
const battLine=p=>el('div','batt'+(p.batt_pct!=null&&p.batt_pct<25||signal(p.rssi)==='weak'?' low':''),battText(p)+radioText(p));
function card(q,zoom){
  // hors partie, la carte montre ce que le joueur aura au prochain depart
  const p=['idle','setup','countdown','over'].includes(phase)?{...q,hp:q.hp_max,ammo:q.mag,deaths:0,out:false,disabled:false,removed:false}:q;
  const c=el('div','card'+(p.out||p.disabled||p.removed?' ko':'')+(p.out||p.removed?' out':''));c.style.setProperty('--c',COL[p.team]);
  c.dataset.ko=t(p.removed?'card.removed':p.out?'card.out':'card.eliminated');
  if(p.address in lastHp&&p.hp<lastHp[p.address].hp)lastHp[p.address].t=Date.now();
  lastHp[p.address]={hp:p.hp,t:lastHp[p.address]?.t||0};
  if(Date.now()-lastHp[p.address].t<450)c.classList.add('flash');
  const tag=el('div','tag');tag.append(el('b','',t('team.'+p.team)),el('span',!p.connected&&phase==='play'?'lost':'',t('card.slot',{n:p.number})+' \u00b7 '+t(p.connected?'card.online':phase==='play'?'card.lost':'card.offline')));
  c.append(tag);
  const head=!zoom&&ava('card'+p.address,p,'tete','ava');if(head)c.append(head);
  const pic=!head&&['blaster'+p.number,'blaster'].find(n=>images.includes(n));
  if(pic){const im=el('img','photo');im.src='/img/'+pic;c.append(im)}
  c.append(el('div','name',p.name));
  const r=p.hp!=null&&p.hp_max?Math.min(1,p.hp/p.hp_max):0;
  const hp=el('div','hp');hp.append(el('strong','',p.hp??'-'),el('span','','/ '+(p.hp_max??'-')+' '+t('card.hp')));c.append(hp);
  const bar=el('div','bar'),fill=el('i');bar.style.setProperty('--seg',(100/Math.min(25,p.hp_max||10))+'%');
  fill.style.width=(r*100)+'%';fill.style.background=r>.5?'var(--ok)':r>.25?'var(--warn)':'var(--bad)';bar.append(fill);c.append(bar);
  const l=el('div','lives');
  if(!p.lives_max)l.textContent=t('card.unlimited_lives');
  else if(p.lives_max<=10)for(let i=0;i<p.lives_max;i++)l.append(el('i',i<p.lives_max-p.deaths?'':'gone','\u2665'));
  else l.textContent='\u2665 '+Math.max(0,p.lives_max-p.deaths)+' / '+p.lives_max;
  c.append(l);
  const am=el('div','ammo'),left=p.ammo??p.mag;
  if(p.mag&&p.mag<=30){for(let i=0;i<p.mag;i++)am.append(el('i',i<left?'':'gone'))}else am.textContent=t('card.ammo',{n:left??'-'});
  if(left===0)am.append(el('em','',t('card.reload')));
  c.append(am);
  c.append(el('div','specs',(p.model?p.model+' \u00b7 ':'')+t('card.specs',{damage:p.eff_damage??'-',respawn:p.eff_respawn??'-',mag:p.mag??'-',reload:p.eff_reload??'-'})));
  c.append(battLine(p));
  const nums=el('div','nums');
  [['kills',p.kills],['hits',p.hits_given],['taken',p.hits_taken],['shots',p.shots]].forEach(([k,v])=>{
    const d=el('div');d.append(el('b','',v),el('span','',t('card.'+k)));nums.append(d)});
  c.append(nums);return c}
// grand ecran (TV) : une colonne par joueur, et les cartes retrecies jusqu'a tenir sans defiler
function fitCards(n){
  const g=$('#cards'),wide=innerWidth>=900&&n>0;
  g.classList.toggle('fit',wide);g.style.zoom='';g.style.gridTemplateColumns='';
  if(!wide)return;
  g.style.gridTemplateColumns='repeat('+(n<=4?n:Math.ceil(n/2))+',minmax(0,420px))';
  // hauteur visible dans la meme unite que offsetTop, quel que soit le zoom de la page
  const height=$('header').offsetWidth*innerHeight/innerWidth;
  let top=0;for(let e=g;e;e=e.offsetParent)top+=e.offsetTop;
  if(!g.offsetHeight)return;
  const z=Math.max(.6,Math.min(1,(height-top-16)/g.offsetHeight));
  if(z<1)g.style.zoom=z}
addEventListener('resize',()=>fitCards($('#cards').querySelectorAll('.card').length));
let setupKey='',removing={};
function setup(players,locked,live){
  $('#locked').hidden=!locked;
  const key=LANG+locked+live+players.map(p=>[p.in_match,p.removed,p.address,p.custom_name,p.team,p.hp_start,p.lives_max,p.damage,p.respawn,p.ammo_max,p.reload,p.avatar,p.batt,p.batt_pct,signal(p.rssi),p.model,avatars.length]).join();
  if(key===setupKey||(!locked&&$('#setup').contains(document.activeElement)))return; setupKey=key;
  $('#setup').replaceChildren(...players.map(p=>{
    const c=el('div','card panel');c.style.setProperty('--c',COL[p.team]);c.append(el('div','tag',t('setup.blaster',{address:p.address})));
    const field=(label,k,type)=>{const l=el('label','',t(label)),i=el('input');i.type=type;i.value=p[k];
      if(k==='custom_name'){i.placeholder=p.name;i.maxLength=20;i.setAttribute('list','names')}
      i.onchange=()=>send({action:'player',address:p.address,[k==='custom_name'?'name':k]:i.value});l.append(i);c.append(l)};
    field('setup.name','custom_name','text');
    const l=el('label','',t('setup.team')),s=el('select');
    ['team.0','team.1','team.ffa'].forEach((k,n)=>{const o=el('option','',t(k));o.value=n;s.append(o)});s.value=p.team;
    s.onchange=()=>{s.blur();send({action:'player',address:p.address,team:s.value})};l.append(s);c.append(l);
    if(avatars.length){c.append(el('label','',t('setup.avatar')));const grid=el('div','picker');
      avatars.forEach(id=>{const b=el('button',id===p.avatar?'sel':''),im=el('img');im.src='/avatar/'+id+'-tete-3.webp';im.alt=b.title=t('avatar.'+id);b.append(im);
        b.onclick=()=>{b.blur();send({action:'player',address:p.address,avatar:id})};grid.append(b)});c.append(grid)}
    else c.append(el('label','',t('setup.no_avatars')));
    c.append(battLine(p));
    if(p.batt!=null){const full=el('button','',t('setup.batt_full'));full.onclick=()=>{full.blur();send({action:'player',address:p.address,batt_full:1})};c.append(full)}
    field('setup.hp_start','hp_start','number');
    field('setup.lives','lives_max','number');
    field('setup.damage','damage','number');
    field('setup.respawn','respawn','number');
    field('setup.ammo','ammo_max','number');
    field('setup.reload','reload','number');
    const all=el('button','',t('setup.copy_all'));all.style.marginTop='12px';
    all.onclick=()=>{setupKey='';setTimeout(()=>send({action:'copy',address:p.address}),300)};c.append(all);
    if(locked)c.querySelectorAll('input,select,button').forEach(x=>x.disabled=true);
    // seule action possible pendant la partie : retirer le joueur, en deux appuis
    if(live&&p.removed)c.append(el('p','hint',t('setup.removed')));
    else if(live&&p.in_match){const armed=()=>Date.now()-removing[p.address]<3000,label=()=>t(armed()?'btn.confirm':'setup.remove');
      const out=el('button','remove',label());out.style.cssText='display:block;width:100%;margin-top:12px';
      out.onclick=()=>{if(armed()){delete removing[p.address];send({action:'remove',address:p.address});return}
        removing[p.address]=Date.now();out.textContent=label();setTimeout(()=>out.textContent=label(),3100)};c.append(out)}
    return c}))}

// ---- blaster hors de portee en pleine partie : une petite pastille, sans rien bloquer
function lostPill(s){
  const names=['play','pause','resume'].includes(s.phase)?s.players.filter(p=>p.in_match&&!p.connected&&!p.removed).map(p=>p.name):[];
  $('#lost').hidden=!names.length;if(names.length)$('#lost').textContent=t('live.out_of_range',{names:names.join(', ')})}

// ---- fin de partie : un blaster n'a pas rendu son etat, on demande de le reconnecter
function syncScreen(sync){
  const box=$('#sync'),opening=box.hidden&&!!sync;box.hidden=!sync;if(!sync)return;
  $('#syncwho').replaceChildren(...sync.players.map(p=>{const li=el('li','',p.name);li.style.setProperty('--c',COL[p.team]);return li}));
  $('#syncleft').textContent=t('sync.left',{time:duration(sync.left)});
  if(opening&&document.body.classList.contains('view'))box.querySelector('button').focus({preventScroll:true})}

// ---- voix : avancement de la creation et temps restant
const duration=s=>s<60?t('time.seconds',{s}):t('time.minutes',{m:Math.floor(s/60),s:s%60});
function voiceStatus(v){
  const busy=v.state==='running',pct=v.total?Math.round(100*v.done/v.total):0;
  $('#vfill').style.width=pct+'%';
  $('#vstate').textContent=t({running:'voice.running',ready:'voice.ready',missing:'voice.missing',network:'voice.error_network',partial:'voice.error_partial',unavailable:'voice.unavailable'}[v.state],
    {done:v.done,total:v.total,n:v.missing});
  $('#veta').textContent=!busy?'':v.eta==null?t('voice.eta_wait'):t('voice.eta',{time:duration(v.eta)});
  $('#vstate').className=['network','partial','unavailable'].includes(v.state)?'bad':'';
  $('#vmake').disabled=busy||v.state==='ready'||v.state==='unavailable';
  $('nav [data-t=opts]').textContent=t('tab.settings')+(busy?' \u00b7 '+pct+' %':'')}
function options(list,items){
  const key=LANG+JSON.stringify(items);if(list.dataset.key===key)return;list.dataset.key=key;
  list.replaceChildren(...items.map(([v,label])=>{const x=el('option','',label);x.value=v;return x}))}

// ---- changement de langue : textes fixes, boutons du menu et ecrans deja dessines
function relabel(){
  camLabel();paceLabel();oledLabel();sndLabel();fullLabel();
  setupKey=zoomKey='';
  if(!$('#end').hidden&&result)showEnd()}

let prev='',goUntil=0;
async function tick(){
  try{
    const s=await (await fetch('/state')).json();
    if(await loadLanguage(s.lang)){result=s.result;avatars=s.avatars;relabel()}
    voiceId=s.voice;
    document.body.classList.toggle('can',s.can);
    images=s.images;phase=s.phase;avatars=s.avatars;
    document.body.classList.toggle('playing',['play','pause','resume'].includes(s.phase));
    if(images.includes('logo')&&!$('#brand img')){const im=el('img');im.src='/img/logo';$('#brand').replaceChildren(im)}
    const art=images.includes('background')?'linear-gradient(#070b1255,#070b1255),url(/img/background)':'';
    if($('#fx').dataset.art!==art){$('#fx').dataset.art=art;$('#bg').style.backgroundImage=art;document.body.classList.toggle('art',!!art)}
    $('#clock').textContent=Math.floor(s.left/60)+':'+String(s.left%60).padStart(2,'0');
    $('.timer').classList.toggle('low',s.phase==='play'&&s.left<=10);
    $('#phase').textContent=t('phase.'+s.phase);
    $('#msg').textContent=s.message?t(s.message.key,s.message.vars):'';
    $('#vol').textContent=s.opts.volume?s.opts.volume+' / 31':t('volume.muted');
    $('#addr').textContent=s.address?t('menu.tv_address',{address:s.address}):'';
    announce(s);
    music(s.music_track,s.phase);
    const pb=$('#pause'),held=s.phase==='pause'||s.phase==='resume';
    pb.dataset.a=held?'resume':'pause';pb.textContent=t(held?'btn.resume':'btn.pause');pb.disabled=!['play','pause'].includes(s.phase);
    $('#hold').hidden=s.phase!=='pause';
    if((prev==='countdown'||prev==='resume')&&s.phase==='play')goUntil=Date.now()+1200;prev=s.phase;
    const go=Date.now()<goUntil,cnt=$('#count'),n=s.phase==='countdown'?s.left:s.resume_in;cnt.hidden=!(go||n>0);cnt.textContent=go?t('count.go'):n;
    const busy=['play','pause','resume','countdown','setup','closing','sync'].includes(s.phase),onStart=document.activeElement===$('[data-a=start]');$('[data-a=start]').disabled=busy;$('[data-a=stop]').disabled=['idle','over','sync'].includes(s.phase);syncScreen(s.sync);$('#bonus').hidden=!['play','pause','resume'].includes(s.phase);
    if(busy&&onStart&&document.body.classList.contains('view'))$('[data-a=stop]').focus();$('[data-a=unstick]').disabled=busy;
    $('#log').textContent=s.log.join('\n');
    $('#cards').replaceChildren(...s.players.map(p=>card(p)));
    if(!s.players.length)$('#cards').textContent=t(s.scanning?'live.scanning':'live.press_scan');
    $('#feed').replaceChildren(...s.feed.slice(0,8).map(e=>el('div','',e.time+'  '+eventText(e))));
    const rank=[...s.players].sort((a,b)=>b.kills-a.kills||a.deaths-b.deaths||b.hits_given-a.hits_given);
    $('#mvp').textContent=s.phase==='over'&&rank[0]?.kills?t('live.best_agent',{name:rank[0].name}):'';
    const tiles=board(s.score),goal=s.goal.value;
    if(goal&&tiles.length)tiles.forEach(x=>x.lastChild.append(el('small','',' / '+goal)));
    else if(goal){const d=el('div');d.style.setProperty('--c','var(--warn)');d.append(el('span','',t('board.first_to')),el('b','',goal),el('span','',tn('board.eliminations',goal)));tiles.push(d)}
    $('#board').hidden=!tiles.length;$('#board').replaceChildren(...tiles);
    fitCards(s.players.length);
    $('#rows').replaceChildren(...rank.map((p,i)=>{const tr=el('tr');
      [i+1,p.name,p.kills,p.deaths,p.hits_given,p.hits_taken,p.shots,p.shots?Math.min(100,Math.round(100*p.hits_given/p.shots))+' %':'-']
        .forEach(v=>tr.append(el('td','',v)));tr.children[1].style.color=COL[p.team];return tr}));
    await ranking(s);lostPill(s);
    setup(s.players,busy,['play','pause','resume'].includes(s.phase));
    director(s);
    result=s.result;$('#again').hidden=!result;
    if(!result){$('#end').hidden=true;shown=0}
    else if(closed!==result.id&&shown!==result.id){shown=result.id;showEnd();say(result.voice)}
    options($('[data-o=siren]'),s.sirens.map(([v,label])=>[v,label||t('siren.'+v)]));
    options($('[data-o=music]'),[['',t('music.auto')],['off',t('music.off')],...s.music]);
    options($('[data-o=lang]'),s.languages);
    options($('[data-o=voice]'),s.voices.map(([label,v])=>[v,label]));
    const current={...s.opts,lang:s.lang,voice:s.voice};
    document.querySelectorAll('[data-o]').forEach(i=>{if(i!==document.activeElement){const v=current[i.dataset.o];i.value=i.tagName==='SELECT'&&!('raw' in i.dataset)?(v?'1':''):v}});
    voiceStatus(s.voicegen);
  }catch(e){console.error(e);$('#msg').textContent=t('live.server_lost')}
  setTimeout(tick,500)}
tick();
