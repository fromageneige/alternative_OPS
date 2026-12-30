// Outils communs, onglets, menu et telecommande de la TV
const $=s=>document.querySelector(s), COL=['#ff3b4e','#2f8bff','#b06cff'];
const LOCAL=['127.0.0.1','localhost'].includes(location.hostname);
if(location.pathname==='/tv'||!LOCAL)document.body.classList.add('view');
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
function send(o){fetch('/cmd',{method:'POST',headers:{'Content-Type':'application/json','X-Alternative-Ops':'1'},body:JSON.stringify(o)})}
let armed=0;
document.querySelectorAll('[data-a]').forEach(b=>b.onclick=()=>{
  if(b.dataset.a==='stop'&&Date.now()-armed>3000){armed=Date.now();b.textContent=t('btn.confirm');setTimeout(()=>b.textContent=t('btn.stop'),3000);return}
  armed=0;if(b.dataset.a==='stop')b.textContent=t('btn.stop');send({action:b.dataset.a})});
document.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>send({action:'time',seconds:+b.dataset.time}));
function tab(b){document.querySelectorAll('nav button[data-t]').forEach(x=>x.classList.toggle('on',x===b));
  document.querySelectorAll('main section').forEach(s=>s.hidden=s.id!==b.dataset.t)}
document.querySelectorAll('nav button[data-t]').forEach(b=>b.onclick=()=>{showMenu(false);tab(b)});
function showMenu(on){$('#menu').hidden=!on}
$('#opt').onclick=()=>showMenu($('#menu').hidden);
addEventListener('click',e=>{if(!e.target.closest('#menu,#opt'))showMenu(false)});
document.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>send({action:'volume',delta:+b.dataset.v}));
$('#hear').onclick=()=>{const n=$('[data-o=siren]').value;unlockNow();playNow(sirenUrl(n,5),false)};
$('#vmake').onclick=()=>send({action:'voices'});
$('#vtry').onclick=()=>{unlockNow();playNow(sayUrl(['armed','ready']),false)};
document.querySelectorAll('[data-o]').forEach(i=>i.onchange=()=>send({action:'options',[i.dataset.o]:i.value}));

// telecommande : les fleches deplacent la selection, OK active, Retour revient au direct
const usable=()=>[...document.querySelectorAll($('#end').hidden?'button':'#end button')].filter(b=>!b.disabled&&b.offsetParent&&getComputedStyle(b).visibility!=='hidden');
addEventListener('keydown',e=>{
  if(e.keyCode===461&&!$('#end').hidden){closeEnd();return}
  if((e.keyCode===461||e.key==='Escape')&&!$('#menu').hidden){showMenu(false);$('#opt').focus();return}
  if(e.keyCode===461){tab($('nav [data-t=live]'));return}
  const d={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!d||!document.body.classList.contains('view'))return;
  e.preventDefault();const list=usable(),cur=document.activeElement;
  if(!list.includes(cur)){(list.find(b=>b.dataset.a==='start')||list[0])?.focus();return}
  const mid=b=>{const r=b.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]},[x,y]=mid(cur);let best,score=1e9;
  for(const b of list){if(b===cur)continue;const[bx,by]=mid(b),fwd=(bx-x)*d[0]+(by-y)*d[1],side=Math.abs((bx-x)*d[1])+Math.abs((by-y)*d[0]);
    if(fwd>5&&fwd+side*3<score){score=fwd+side*3;best=b}}
  if(best)best.focus();else($('#end').hidden?window:$('#end')).scrollBy(0,d[1]*250)});
