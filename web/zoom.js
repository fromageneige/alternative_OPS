// zoom automatique sur les joueurs : priorite a l'action, sinon chacun son tour
let camOn=location.pathname==='/tv'&&innerWidth>=900,focus=null,nextAuto=0,pauseUntil=0,mem={},seenAt={};
try{const c=localStorage.getItem('zoom');if(c)camOn=c==='oui'}catch(e){}
function camLabel(){$('#cam').textContent=t(camOn?'zoom.on':'zoom.off')}
function hideFocus(){focus=null;$('#focus').hidden=true}
// rythme des zooms (secondes) : repos minimal entre deux, zoom spontane apres (0 = jamais), importance minimale
const PACE={calm:{gap:30,auto:0,min:2},normal:{gap:15,auto:25,min:1},frequent:{gap:5,auto:10,min:1}};
let pace='normal',freeAt=0;
try{const r=localStorage.getItem('pace');if(PACE[r])pace=r}catch(e){}
function paceLabel(){$('#pace').textContent=t('zoom.pace',{pace:t('pace.'+pace)})}
$('#pace').onclick=()=>{const n=Object.keys(PACE);pace=n[(n.indexOf(pace)+1)%n.length];freeAt=nextAuto=0;
  try{localStorage.setItem('pace',pace)}catch(e){}paceLabel()};
$('#cam').onclick=()=>{camOn=!camOn;try{localStorage.setItem('zoom',camOn?'oui':'non')}catch(e){}camLabel();pauseUntil=0;nextAuto=Date.now()+3000;if(!camOn)hideFocus()};
// 25 positions, de -8 à +8 pixels, parcourues en zigzag : un pas toutes les 30 s
const SHIFTS=[];for(let r=0;r<5;r++)for(let c=0;c<5;c++)SHIFTS.push([((r%2?4-c:c)-2)*4,(r-2)*4]);
let oled=true,shiftAt=12;try{oled=localStorage.getItem('oled')!=='non'}catch(e){}
function shift(){const [x,y]=oled?SHIFTS[shiftAt]:[0,0],st=document.documentElement.style;st.setProperty('--px',x+'px');st.setProperty('--py',y+'px')}
function oledLabel(){$('#oled').textContent=t(oled?'oled.on':'oled.off')}
$('#oled').onclick=()=>{oled=!oled;try{localStorage.setItem('oled',oled?'oui':'non')}catch(e){}oledLabel();shift()};
// aller puis retour, pour ne jamais sauter d'un coin à l'autre
let shiftDir=1;setInterval(()=>{if(shiftAt+shiftDir<0||shiftAt+shiftDir>=SHIFTS.length)shiftDir=-shiftDir;shiftAt+=shiftDir;shift()},30000);
// une touche ou un clic rend la main : le zoom se ferme sans rien activer d'autre
function userActs(e){const open=!$('#focus').hidden;pauseUntil=Date.now()+(open?30000:15000);
  if(open){e.preventDefault();e.stopPropagation();hideFocus()}}
addEventListener('keydown',userActs,true);addEventListener('click',e=>{if(e.target.id!=='cam')userActs(e)},true);
// ---- ecran de zoom : la situation du joueur en un coup d'oeil
const ICONS={
  heart:'<path d="M12 20S3 14.5 3 8.8A4.8 4.8 0 0 1 12 6a4.8 4.8 0 0 1 9 2.8C21 14.500 12 20 12 20Z"/>',
  ammo:'<path d="M5 21v-9c0-4 1.500-7 3-8 1.500 1 3 4 3 8v9zM13 21v-9c0-4 1.500-7 3-8 1.500 1 3 4 3 8v9zM5 17h6M13 17h6"/>',
  ok:'<path d="M12 3 4 6v6c0 5 3.500 7.500 8 9 4.500-1.500 8-4 8-9V6Z"/><path d="m8.500 12 2.500 2.500 4.500-5"/>',
  hit:'<path d="M12 3 4 6v6c0 5 3.500 7.500 8 9 4.500-1.500 8-4 8-9V6Z"/><path d="m13 7-3 5h4l-3 5"/>',
  danger:'<path d="M12 3 2 20h20Z"/><path d="M12 10v4M12 17.500v.100"/>',
  skull:'<path d="M5 15a8 8 0 1 1 14 0v3h-3v3H8v-3H5Z"/><circle cx="9" cy="11.500" r="1.600"/><circle cx="15" cy="11.500" r="1.600"/><path d="M11 17v1M13 17v1"/>',
  reload:'<path d="M20 12a8 8 0 1 1-2.500-5.800"/><path d="M20 3v5h-5"/>',
  lost:'<path d="M2 9a15 15 0 0 1 20 0M6 13a9 9 0 0 1 12 0M10 17a4 4 0 0 1 4 0M4 3l16 18"/>',
  target:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 1v5M12 18v5M1 12h5M18 12h5"/>',
  hits:'<path d="M3 12h13M11 6l6 6-6 6M21 5v14"/>',
  crown:'<path d="M3 18 2 7l6 4 4-7 4 7 6-4-1 11Z"/>',
  trophy:'<path d="M7 4h10v5a5 5 0 0 1-10 0ZM7 6H3c0 4 2 5 4 5M17 6h4c0 4-2 5-4 5M12 14v4M8 21h8"/>',
  signal:'<path d="M4 20v-4M10 20v-8M16 20V8M22 20V4"/>',
  battery:'<path d="M3 8h16v8H3zM22 11v2M6 11v2"/>',
  fire:'<path d="M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 2-6 2 1 2 3 2 3s3-3 2-8Z"/>'};
function ico(name,cls){const t=document.createElement('template');
  t.innerHTML='<svg class="ico'+(cls?' '+cls:'')+'" viewBox="0 0 24 24">'+ICONS[name]+'</svg>';return t.content.firstChild}
function tile(icon,title,color){const t=el('div','tile'),h=el('h5');if(color)t.style.setProperty('--k',color);h.append(ico(icon),el('span','',title));t.append(h);return t}
function big(v,small){const b=el('div','big',v);if(small)b.append(el('small','',' '+small));return b}
let zoomKey='',zoomHp={};
function zoomScreen(s,p,why){
  const ps=s.players,box=$('#focus'),stage=box.firstChild;
  const order=[...ps].sort((a,b)=>b.kills-a.kills||a.deaths-b.deaths||b.hits_given-a.hits_given);
  const rank=order.findIndex(x=>x.address===p.address)+1;
  const gap=rank===1?(order[1]?p.kills-order[1].kills:0):order[0].kills-p.kills;
  const by=ps.find(x=>x.address===p.hit_by),aim=ps.find(x=>x.address===p.last_target);
  const streak=mem[p.address]?.streak||0,alive=ps.filter(x=>!x.out).length;
  const sides=[0,1].map(t=>ps.filter(x=>x.team===t)),teams=sides[0].length&&sides[1].length;
  const score=[0,1].map(t=>s.score.find(r=>r.team===t)?.points??0);
  const foes=ps.filter(x=>x!==p&&!x.out&&(p.team===2||x.team!==p.team)),dmg=Math.max(0,...foes.map(x=>x.eff_damage||0));
  const tall=box.clientWidth<box.clientHeight;
  const fit=()=>{const w=tall?640:1280,h=tall?1150:720,k=Math.min(box.clientWidth/w,box.clientHeight*.92/h);
    stage.style.transform='scale('+k+') translateX(-50%)'};
  const key=JSON.stringify([{...p,down_for:0,batt:0},why,rank,gap,by?.name,aim?.name,streak,alive,score,dmg,tall,order.length]);
  if(key===zoomKey&&!box.hidden){stage.querySelector('time').textContent=$('#clock').textContent;fit();return}
  zoomKey=key;
  const hit=p.address in zoomHp&&p.hp<zoomHp[p.address];zoomHp[p.address]=p.hp;
  const lives=p.lives_max?Math.max(0,p.lives_max-p.deaths):null,lastLife=p.lives_max>1&&lives===1;
  const r=p.hp!=null&&p.hp_max?Math.max(0,Math.min(1,p.hp/p.hp_max)):1;
  const ammo=p.ammo??p.mag,lowAmmo=ammo>0&&p.mag&&ammo<=p.mag*.25;
  const ok='var(--ok)',warn='var(--warn)',bad='var(--bad)',grey='#8a99b8';
  const [icon,title,text,color,alarm]=
    p.out?['skull',t('state.out'),t('state.out.text'),grey]:
    !p.connected?['lost',t('state.lost'),t('state.lost.text'),warn,1]:
    p.disabled?['skull',t('state.down'),by?t('state.down.by',{name:by.name}):t('state.down.text'),bad]:
    ammo===0?['reload',t('state.reload'),t('state.reload.text'),warn,1]:
    lastLife?['danger',t('state.last_life'),t('state.last_life.text'),bad,1]:
    r<=.3?['danger',t('state.danger'),t('state.danger.text',{hp:p.hp}),bad,1]:
    r<1?['hit',t('state.hit'),t('state.hit.text',{hp:p.hp}),'#ff8a3d']:
    ['ok',t('state.ready'),t('state.ready.text'),ok];
  const top=el('div','ztop'),clock=el('time','',$('#clock').textContent);top.append(el('b','',why),clock);

  const fig=el('div','zfig'),body=ava('zoom'+p.address,p,p.out||p.disabled?'lose':'jeu','zpose');
  if(body){body.classList.toggle('down',!!(p.out||p.disabled));fig.append(body)}
  const name=el('div','zname');name.style.setProperty('--c',COL[p.team]);const sub=el('span','',t('team.'+p.team)+' \u00b7 '+(p.model||t('card.slot',{n:p.number})));
  if(p.batt!=null){sub.append(ico('battery'),el('em','',p.batt_pct!=null?p.batt_pct+' %':String(p.batt)))}
  name.append(el('strong','',p.name),sub);
  if(p.rssi!=null){const radio=el('span');radio.append(ico('signal'),el('em','',t('signal.'+signal(p.rssi))+' \u00b7 '+p.rssi+' dBm'));name.append(radio)}
  fig.append(name);

  const state=el('div','state'+(alarm?' alarm':'')),txt=el('div','txt'),badges=el('div','badges');state.style.setProperty('--s',color);
  txt.append(el('h4','',title),el('p','',text));
  if(p.disabled&&!p.out){const bar=el('span','respawn'),u=el('u'),total=(p.eff_respawn||5)+5;
    u.style.animationDuration=total+'s';u.style.animationDelay=-p.down_for+'s';u.style.animationName='grow';bar.append(u);txt.append(bar)}
  const badge=(i,t,c)=>{const b=el('i');b.style.setProperty('--b',c);b.append(ico(i),el('span','',t));badges.append(b)};
  if(lastLife&&title!==t('state.last_life'))badge('heart',t('zoom.why.last_life'),bad);
  if(lowAmmo)badge('ammo',t('badge.low_ammo'),warn);
  if(streak>=2)badge('fire',t('badge.streak',{n:streak}),'#ff8a3d');
  if(rank===1&&p.kills&&gap>0)badge('crown',t('badge.leading'),warn);
  if(p.batt_pct!=null&&p.batt_pct<=20)badge('battery',t('badge.low_battery'),bad);
  state.append(ico(icon),txt,badges);

  const hpColor=r>.5?ok:r>.25?warn:bad;
  const health=tile('heart',t('tile.health'),hpColor),bar=el('div','bar'),fill=el('i');
  bar.style.setProperty('--seg',(100/Math.min(25,p.hp_max||10))+'%');fill.style.width=(r*100)+'%';fill.style.background=hpColor;bar.append(fill);
  health.append(big(p.hp??'-','/ '+(p.hp_max??'-')),bar,el('div','note',p.out||p.disabled?t('tile.down'):dmg&&p.hp!=null?tn('tile.survives',Math.ceil(p.hp/dmg)):t('tile.hit_points')));
  const life=tile('heart',t('tile.lives'),lives===null?'var(--cyan)':lives<=1?bad:'var(--cyan)');
  if(lives===null)life.append(big('\u221e'),el('div','note',t('tile.unlimited',{n:p.deaths})));
  else{if(p.lives_max<=12){const h=el('div','zhearts'+(p.lives_max>6?' many':''));
      for(let i=0;i<p.lives_max;i++)h.append(ico('heart',i<lives?'':'gone'));life.append(h)}
    else life.append(big(lives,'/ '+p.lives_max));
    life.append(el('div','note',lives?tn('tile.lives_of',lives,{max:p.lives_max}):t('tile.no_lives')))}
  const am=tile('ammo',t('tile.ammo'),ammo===0?bad:lowAmmo?warn:'#ff8a3d'),row=el('div','ammo');
  if(p.mag&&p.mag<=30)for(let i=0;i<p.mag;i++)row.append(el('i',i<ammo?'':'gone'));
  am.append(big(ammo??'-','/ '+(p.mag??'-')),row,el('div','note',t(ammo===0?'tile.reload':'tile.in_magazine')));
  const gauges=el('div','tiles');gauges.append(health,life,am);

  const stats=el('div','tiles four');
  const stat=(i,label,v,note,c)=>{const b=tile(i,label,c);b.append(big(v,note));stats.append(b);return b};
  stat('target',t('tile.kills'),p.kills);
  stat('hits',t('tile.hits'),p.hits_given).append(el('div','note',t('tile.received',{n:p.hits_taken})));
  const acc=p.shots?Math.min(100,Math.round(100*p.hits_given/p.shots)):0,pr=tile('target',t('tile.precision')),ring=el('div','ring');
  ring.style.setProperty('--v',acc);ring.append(el('b','',p.shots?acc+' %':'-'));pr.append(ring);stats.append(pr);
  stat('trophy',t('tile.rank'),ordinal(rank),'/ '+ps.length,rank===1?warn:null);

  const duel=el('div','duel');
  const who=(label,q,icon)=>{const d=el('div');if(q){d.style.setProperty('--k',COL[q.team]);
      if(avatars.length){const im=el('img');im.src='/avatar/'+q.avatar+'-tete-'+q.team+'.webp';im.alt='';d.append(im)}}
    else d.append(ico(icon));
    const box=el('div');box.append(el('span','',label),el('b','',q?q.name:t('duel.nobody')));d.append(box);duel.append(d)};
  who(t('duel.last_shooter'),by,'hit');who(t('duel.last_target'),aim,'target');
  if(teams){const d=el('div','score'),a=el('b','',score[0]),b=el('b','',score[1]);a.style.color=COL[0];b.style.color=COL[1];
    d.append(a,el('span','',t('duel.points')),b);duel.append(d)}
  else{const d=el('div'),box=el('div');box.append(el('span','',t('duel.still_in')),el('b','',alive+' / '+ps.length));d.append(ico('trophy'),box);duel.append(d)}

  const info=el('div','zinfo');info.append(state,gauges,stats,duel);
  const main=el('div','zbody');main.append(fig,info);
  stage.className='stage'+(tall?' tall':'');box.classList.remove('hit');stage.replaceChildren(top,main);
  if(hit){void box.offsetWidth;box.classList.add('hit')}
  box.hidden=false;fit()}
function director(s){
  const now=Date.now(),ps=s.players,P=PACE[pace];
  if(s.phase!=='play'){mem={};seenAt={};nextAuto=freeAt=0;hideFocus();return}
  if(!nextAuto)nextAuto=now+1000*(P.auto||10);
  let ev=null;const note=(p,prio,why)=>{if(!ev||prio>ev.prio)ev={addr:p.address,prio,why}};
  for(const p of ps){const m=mem[p.address];
    if(!m){mem[p.address]={...p,streak:0,active:0};continue}
    const d=p.deaths-m.deaths,k=p.kills-m.kills;let streak=m.streak;
    if(k>0)streak+=k;
    if(k>0)note(p,streak>=2?3:2,streak>=2?t('zoom.why.streak',{n:streak}):t('zoom.why.kill'));
    if(p.out&&!m.out)note(p,5,t('zoom.why.out'));
    else if(d>0&&p.lives_max&&p.lives_max-p.deaths===1)note(p,4,t('zoom.why.last_life_alert'));
    else if(d>0)note(p,1,t('zoom.why.down'));
    const moved=p.shots>m.shots||p.hits_taken>m.hits_taken||p.hits_given>m.hits_given;
    mem[p.address]={...p,streak:d>0?0:streak,active:moved?now:m.active}}
  // fin de partie proche, classement affiche ou joueur en train de naviguer : ecran principal
  if(!camOn||now<pauseUntil||ps.length<2||s.left<=15||!$('#end').hidden||!$('#menu').hidden){hideFocus();return}
  // pendant le repos on ignore les evenements (la voix et le bandeau les annoncent), sauf un "hors jeu"
  if(ev&&ev.prio>=P.min&&(!focus&&now>=freeAt||ev.prio>=5&&(!focus||now-focus.start>3000)))focus={...ev,start:now,until:now+5000};
  else if(focus&&now>focus.until){focus=null;freeAt=now+1000*P.gap;nextAuto=now+1000*P.auto}
  else if(!focus&&P.auto&&now>nextAuto&&now>=freeAt){
    const lastLife=p=>p.lives_max&&p.lives_max-p.deaths===1,low=p=>p.hp!=null&&p.hp_max&&p.hp/p.hp_max<=.4,hot=p=>now-mem[p.address].active<5000;
    const score=p=>(now-(seenAt[p.address]||now-60000))/1000+(low(p)?15:0)+(lastLife(p)?15:0)+(hot(p)?10:0);
    const p=ps.filter(p=>!p.out&&!p.removed&&p.connected).sort((a,b)=>score(b)-score(a))[0];
    if(p)focus={addr:p.address,prio:0,start:now,until:now+6000,why:t('zoom.why.'+(lastLife(p)?'last_life':low(p)?'struggling':hot(p)?'action':'field'))}}
  const p=focus&&ps.find(x=>x.address===focus.addr),box=$('#focus');
  if(!p){box.hidden=true;return}
  seenAt[p.address]=now;
  zoomScreen(s,p,focus.why);box.hidden=false}
