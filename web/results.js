// Ecran de victoire et badges
let result=null,closed=0,shown=0;
function closeEnd(){closed=result?.id;$('#end').hidden=true}
// un badge par joueur : [icone, titre, valeur comparee (null = hors concours), le plus petit gagne, explication]
const AWARDS=[
  ['target','sharp',p=>p.shots>=3?p.precision:null,false,v=>t('award.sharp.detail',{n:v})],
  ['danger','scatter',p=>p.shots>=3?p.precision:null,true,v=>t('award.scatter.detail',{n:v})],
  ['crown','machine',p=>p.kills||null,false,v=>tn('award.machine.detail',v)],
  ['hit','magnet',p=>p.taken,false,v=>t('award.magnet.detail',{n:v})],
  ['ok','elusive',p=>p.taken,true,v=>v?t('award.elusive.detail',{n:v}):t('award.elusive.never')],
  ['fire','trigger',p=>p.shots,false,v=>tn('award.trigger.detail',v)],
  ['ammo','miser',p=>p.shots,true,v=>tn('award.miser.detail',v)],
  ['skull','respawn',p=>p.deaths||null,false,v=>t('award.respawn.detail',{n:v})]];
function awards(players){
  const got=new Map(),give=(p,icon,id,detail)=>got.set(p,[icon,t('award.'+id),detail??t('award.'+id+'.detail')]);
  players.filter(p=>!p.shots).forEach(p=>give(p,'lost','tourist'));
  for(const [icon,id,val,low,detail] of AWARDS){
    const c=players.filter(p=>val(p)!=null);if(c.length<2)continue;
    const all=c.map(val),top=(low?Math.min:Math.max)(...all);
    if(all.every(v=>v===top))continue;                 // tous ex aequo : pas de badge
    const w=c.find(p=>val(p)===top&&!got.has(p));
    if(w)give(w,icon,id,detail(top))}
  players.filter(p=>!got.has(p)).forEach(p=>p.kills?give(p,'trophy','reliable'):give(p,'heart','pacifist'));
  return got}
// score des equipes : le meilleur en tete
function board(table){
  return table.map(r=>{const d=el('div');d.style.setProperty('--c',COL[r.team]);
    d.append(el('span','',r.team===2?r.name:t('board.team'+r.team)),el('b','',r.points));return d})}
function showEnd(){
  const rows=result.rows,end=$('#end');
  const title=el('h2','',t(result.title.key,result.title.vars)),line=el('div','lineup');
  // ecran de victoire : les vainqueurs au centre, le meilleur en grand
  const ranked=rows.map((p,i)=>({...p,rank:i+1})).sort((a,b)=>b.win-a.win||a.rank-b.rank),stage=[];
  ranked.forEach((p,i)=>i%2?stage.unshift([p,i]):stage.push([p,i]));
  const badges=awards(ranked);
  stage.forEach(([p,i])=>{const h=el('div','hero'+(p.win?' win':'')+(i===0?' mvp':'')),plate=el('div','plate');h.style.setProperty('--c',COL[p.team]);
    h.style.animationDelay=(.12*(ranked.length-1-i))+'s';
    if(avatars.length){const im=el('img');im.src='/avatar/'+p.avatar+'-'+(p.win?'win':'lose')+'-'+p.team+'.webp';im.alt='';h.append(im)}
    const [icon,label,detail]=badges.get(p),badge=el('div','award');badge.append(ico(icon),el('i','',label),el('small','',detail));
    plate.append(el('b','',p.name),el('span','',ordinal(p.rank)+' \u00b7 '+t('end.kills',{n:p.kills})+(result.score.length?' \u00b7 '+t('end.points',{n:p.points}):'')),badge,battLine(p));h.append(plate);line.append(h)});
  const sheets=el('div','sheets'+(rows.length>4?' many':'')),max=k=>Math.max(1,...rows.map(p=>p[k]));
  sheets.style.setProperty('--cols',rows.length<=4?rows.length:Math.ceil(rows.length/2));
  rows.forEach((p,i)=>{const sh=el('div','sheet'),top=el('div','top'),ring=el('div','ring'),mid=el('div'),m=el('div','meters');
    sh.style.setProperty('--c',COL[p.team]);ring.style.setProperty('--v',p.precision??0);
    mid.append(el('span','',p.precision==null?'-':p.precision+' %'),el('small','',t('end.precision')));ring.append(mid);
    ['shots','given','taken','kills','deaths'].forEach(k=>{
      const r=el('div','meter'),bar=el('i'),u=el('u');u.style.width=(100*p[k]/max(k))+'%';bar.append(u);r.append(el('span','',t('meter.'+k)),bar,el('b','',p[k]));m.append(r)});
    const h3=el('h3');if(avatars.length){const im=el('img');im.src='/avatar/'+p.avatar+'-tete-'+p.team+'.webp';im.alt='';h3.append(im)}
    h3.append((i+1)+'. '+p.name);top.append(ring,m);sh.append(h3,top,battLine(p));sheets.append(sh)});
  const close=el('button','go',t('end.close'));close.onclick=closeEnd;
  const total=el('div','board');total.append(...board(result.score));total.hidden=!result.score.length;
  end.replaceChildren(title,total,line,sheets,close);end.hidden=false;end.scrollTop=0;
  if(document.body.classList.contains('view'))close.focus({preventScroll:true})}
$('#again').onclick=()=>{closed=0;shown=0};
function fullLabel(){$('#full').textContent=t(document.fullscreenElement?'menu.exit_fullscreen':'menu.fullscreen')}
const root=document.documentElement,goFull=root.requestFullscreen||root.webkitRequestFullscreen;
if(goFull&&document.body.classList.contains('view')){$('#full').hidden=false;
  $('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():goFull.call(root);
  document.addEventListener('fullscreenchange',fullLabel)}
