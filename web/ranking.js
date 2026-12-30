// Classement d'une session a l'autre
let rankView='all',rankData=null,rankVersion=-1,rankLang='',rankArmed={};
// suppression en deux appuis
function twice(key,button,label,action){
  const armed=()=>Date.now()-rankArmed[key]<3000,paint=()=>button.textContent=armed()?t('btn.confirm'):label();
  button.onclick=()=>{if(armed()){delete rankArmed[key];send(action);paint();return}
    rankArmed[key]=Date.now();paint();setTimeout(paint,3100)};
  paint()}
function drawRanking(){
  if(!rankData)return;
  const list=rankData[rankView],n=rankData[rankView==='all'?'matches':'tonight_matches'];
  $('#rankcount').textContent=list.length?tn('rank.count',n):t('rank.empty');
  $('#rankrows').replaceChildren(...list.map((p,i)=>{const tr=el('tr');
    [i+1,p.name,p.matches,p.wins,p.kills,p.deaths,p.precision!=null?p.precision+' %':'-'].forEach(v=>tr.append(el('td','',v)));
    const td=el('td','admin'),x=el('button');twice('p'+p.name,x,()=>'\u00d7',{action:'forget_player',name:p.name});td.append(x);tr.append(td);return tr}));
  $('#forgetlast').disabled=!rankData.matches;
  twice('last',$('#forgetlast'),()=>t('rank.delete_last'),{action:'forget_match'})}
async function ranking(s){
  options($('#names'),s.names.map(n=>[n,'']));
  if(rankVersion!==s.history){rankVersion=s.history;rankData=await (await fetch('/ranking')).json();rankLang=''}
  if(rankLang!==LANG){rankLang=LANG;drawRanking()}}
document.querySelectorAll('[data-rank]').forEach(b=>b.onclick=()=>{rankView=b.dataset.rank;
  document.querySelectorAll('[data-rank]').forEach(x=>x.classList.toggle('on',x===b));drawRanking()});
